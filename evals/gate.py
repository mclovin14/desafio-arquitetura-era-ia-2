"""Gate de qualidade: roda a suíte e compara, item a item, com a baseline v1.

Uso: make gate  (ou python -m evals.gate). Sai com código diferente de zero quando reprova.
"""

import json
import sys

from .run import EVALS, run

BASELINE = EVALS / "baselines" / "v1-baseline.json"


def failures(item, before):
    """Por que este item reprova o gate; lista vazia se não reprova."""
    status = item["status"]
    if status == "ERROR":
        return ["erro de avaliador"]
    if status == "PASS":
        return []
    if item["incident"]:
        return ["item de incidente falhando"]
    if before == "PASS":
        return ["regressão"]
    if before is None:
        return ["item novo falhando"]
    return []


def main():
    try:
        baseline = {i["id"]: i["status"] for i in json.loads(BASELINE.read_text(encoding="utf-8"))["items"]}
        report = run()
    except Exception as error:
        print(f"gate: REPROVADO (a suíte não executou: {type(error).__name__}: {error})")
        return 2

    print("\n=== comparação com a baseline v1 ===")
    totals = {}
    for item in report["items"]:
        before = baseline.get(item["id"])
        label = f"{item['id']}" + (f" ({item['incident']})" if item["incident"] else "")
        print(f"{item['status']:5} {label:55} baseline: {before or 'NOVO':5}  agora: {item['status']}")
        if item["reason"]:
            print(f"      motivo: {item['reason']}")
        for why in failures(item, before):
            totals[why] = totals.get(why, 0) + 1

    missing = sorted(set(baseline) - {i["id"] for i in report["items"]})
    for item_id in missing:
        print(f"AUSENTE {item_id}  baseline: {baseline[item_id]}  motivo: item removido da suíte")
    if missing:
        totals["item da baseline ausente"] = len(missing)
    if not report["items"]:
        totals["suíte vazia"] = 1

    if totals:
        print("gate: REPROVADO (" + ", ".join(f"{count} {why}" for why, count in totals.items()) + ")")
        return 1
    print("gate: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
