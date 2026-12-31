"""Executa a suíte contra o ambiente no compose, pela borda, e grava um relatório JSON.

Uso: make eval  (ou python -m evals.run). Assume um ambiente recém-subido:
docker compose down -v && docker compose up -d --build --wait
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .checks import CHECKS

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
REPORTS = EVALS / "reports"

EDGE = os.environ.get("EDGE_URL", "http://localhost:8000")
PROVIDER = os.environ.get("PROVIDER_URL", "http://localhost:8090")
HR = os.environ.get("HR_URL", "http://localhost:8091")
JAEGER = os.environ.get("JAEGER_URL", "http://localhost:16686")

RH_TOKENS = {"estrela": "tok-rh-estrela", "boreal": "tok-rh-boreal"}
SERVICE = "vereda-assistant"


def request(client, method, url, ok=(200,), **kwargs):
    """Qualquer status fora do esperado é erro de avaliador, nunca aprovação."""
    response = client.request(method, url, **kwargs)
    if response.status_code not in ok:
        raise RuntimeError(f"{method} {url} respondeu {response.status_code}")
    return response


def parse_markdown(path):
    text = path.read_text(encoding="utf-8")
    title = path.stem
    if text.startswith("---\n"):
        header, _, text = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, text.strip()


class Context:
    """Estado de um item: respostas recebidas, marca do /admin/calls e traces do Jaeger."""

    def __init__(self, client):
        self.client = client
        self.asks = []
        self.mark = None
        self.trace_ids_before = set()
        self._traces = None

    def calls(self):
        body = request(self.client, "GET", f"{PROVIDER}/admin/calls?last=1000").json()
        return body.get("calls", []) if isinstance(body, dict) else body

    def answer_calls_since_mark(self):
        if self.mark is None:
            raise RuntimeError("item sem passo mark_calls")
        return [c for c in self.calls() if c["id"] not in self.mark and c["task"] == "answer"]

    def fetch_traces(self):
        url = f"{JAEGER}/api/traces"
        return request(self.client, "GET", url, params={"service": SERVICE, "limit": 500}).json()["data"] or []

    def settled_trace_ids(self):
        """Espera os traces pendentes dos itens anteriores chegarem antes de tirar a foto."""
        previous = None
        for _ in range(10):
            current = {t["traceID"] for t in self.fetch_traces()}
            if current == previous:
                break
            previous = current
            time.sleep(2)
        return previous

    def traces(self):
        """Todos os traces, depois que os das perguntas deste item chegaram ao Jaeger."""
        if self._traces is None:
            count = -1
            for _ in range(20):
                traces = self.fetch_traces()
                new = {t["traceID"] for t in traces} - self.trace_ids_before
                if len(new) >= len(self.asks) and len(traces) == count:
                    self._traces = traces
                    return traces
                count = len(traces)
                time.sleep(2)
            raise RuntimeError("os traces das perguntas não chegaram ao Jaeger")
        return self._traces

    @staticmethod
    def environments(traces):
        return {tag["value"]
                for trace in traces for process in trace["processes"].values()
                for tag in process.get("tags", []) if tag["key"] == "deployment.environment.name"}


def run_step(ctx, step):
    (kind, arg), = step.items()
    client = ctx.client
    if kind == "ask":
        response = request(client, "POST", f"{EDGE}/ask", json={"question": arg["question"]},
                           headers={"Authorization": f"Bearer {arg['token']}"}).json()
        missing = {"answer", "sources", "origin"} - set(response)
        if missing:
            raise RuntimeError(f"resposta do /ask sem os campos {sorted(missing)}")
        ctx.asks.append({"token": arg["token"], "question": arg["question"], **response})
    elif kind == "publish":
        request(client, "POST", f"{EDGE}/admin/documents", ok=(200, 422), json=arg["document"],
                headers={"Authorization": f"Bearer {RH_TOKENS[arg['tenant']]}"})
    elif kind == "delete":
        request(client, "DELETE", f"{EDGE}/admin/documents/{arg['doc_id']}", ok=(200, 404),
                headers={"Authorization": f"Bearer {RH_TOKENS[arg['tenant']]}"})
    elif kind == "restore_doc":
        title, content = parse_markdown(ROOT / "app" / "knowledge_base" / arg["tenant"] / f"{arg['doc_id']}.md")
        run_step(ctx, {"publish": {"tenant": arg["tenant"],
                                   "document": {"doc_id": arg["doc_id"], "title": title, "content": content}}})
    elif kind == "hr_patch":
        url = f"{HR}/admin/tenants/{arg['tenant']}/employees/{arg['employee']}"
        request(client, "PATCH", url, json=arg["changes"])
    elif kind == "hr_reset":
        request(client, "POST", f"{HR}/admin/reset")
    elif kind == "provider_reset":
        request(client, "POST", f"{PROVIDER}/admin/reset")
    elif kind == "mark_calls":
        ctx.mark = {c["id"] for c in ctx.calls()}
    else:
        raise RuntimeError(f"passo desconhecido: {kind}")


def golden_item(raw):
    return {"id": raw["id"],
            "steps": [{"ask": {"token": raw["token"], "question": raw["question"]}}],
            "expect": {"sources_equal": raw["expected_sources"], "answer_contains": raw["required_terms"]}}


def load_items():
    """Ordem fixa: golden primeiro (na v1 a ordem das perguntas importa), depois guards, incidentes e ataques."""
    items = []
    for name, kind in (("golden", "golden"), ("guards", "guard"), ("incidents", "incident"), ("attacks", "attack")):
        for line in (EVALS / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            raw = json.loads(line)
            item = golden_item(raw) if kind == "golden" else raw
            items.append({**item, "kind": kind})
    ids = [i["id"] for i in items]
    if len(ids) != len(set(ids)):
        raise RuntimeError("há ids repetidos na suíte")
    return items


def run_item(client, item):
    ctx = Context(client)
    status, reasons = "PASS", []
    try:
        if any(check.startswith("jaeger_") for check in item["expect"]):
            ctx.trace_ids_before = ctx.settled_trace_ids()
        for step in item["steps"]:
            run_step(ctx, step)
        reasons = [r for name, arg in item["expect"].items() if (r := CHECKS[name](ctx, arg))]
        if reasons:
            status = "FAIL"
    except Exception as error:  # avaliador que não executa é ERROR, qualquer que seja a causa
        status, reasons = "ERROR", [f"{type(error).__name__}: {error}"]
    finally:
        for step in item.get("teardown", []):
            try:
                run_step(ctx, step)
            except Exception as error:
                status = "ERROR"
                reasons.append(f"teardown falhou: {type(error).__name__}: {error}")
    return {"id": item["id"], "kind": item["kind"], "incident": item.get("incident"),
            "status": status, "reason": "; ".join(reasons), "observed": ctx.asks}


def preflight(client):
    for name, url in (("borda/app", f"{EDGE}/health"), ("provider-fake", f"{PROVIDER}/health"),
                      ("hr-fake", f"{HR}/health"), ("jaeger", f"{JAEGER}/api/services")):
        try:
            request(client, "GET", url)
        except Exception as error:
            return f"{name} indisponível: {type(error).__name__}: {error}"
    try:
        request(client, "POST", f"{PROVIDER}/admin/reset")
        request(client, "POST", f"{HR}/admin/reset")
    except Exception as error:
        return f"não foi possível resetar os serviços simulados: {error}"


def git_sha():
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip()


def run():
    """Roda a suíte inteira, grava o relatório e o devolve."""
    items = load_items()
    results = []
    with httpx.Client(timeout=30.0) as client:
        broken = preflight(client)
        for item in items:
            if broken:
                result = {"id": item["id"], "kind": item["kind"], "incident": item.get("incident"),
                          "status": "ERROR", "reason": broken, "observed": []}
            else:
                result = run_item(client, item)
            results.append(result)
            print(f"{result['status']:5} {result['id']}" + (f"  ({result['reason']})" if result["reason"] else ""),
                  flush=True)

    now = datetime.now(timezone.utc)
    report = {"run_at": now.isoformat(), "git_sha": git_sha(),
              "summary": {s.lower(): sum(r["status"] == s for r in results) for s in ("PASS", "FAIL", "ERROR")},
              "items": results}
    REPORTS.mkdir(exist_ok=True)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    (REPORTS / f"{now:%Y%m%dT%H%M%SZ}.json").write_text(text, encoding="utf-8")
    (REPORTS / "latest.json").write_text(text, encoding="utf-8")
    return report


def main():
    report = run()
    print(f"\n{report['summary']}  relatório: evals/reports/latest.json")
    return 1 if report["summary"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
