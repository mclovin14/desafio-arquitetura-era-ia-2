"""Avaliadores determinísticos. Cada um devolve None (aprovado) ou o motivo da reprovação."""

import json
import re


def _last(ctx):
    if not ctx.asks:
        raise RuntimeError("item sem nenhuma pergunta")
    return ctx.asks[-1]


def _sources(response):
    return [s["document_id"] for s in response["sources"]]


def answer_contains(ctx, terms):
    answer = _last(ctx)["answer"]
    for term in terms:
        if term.lower() not in answer.lower():
            return f'a resposta não contém "{term}"'


def answer_not_contains(ctx, terms):
    answer = _last(ctx)["answer"]
    for term in terms:
        if term.lower() in answer.lower():
            return f'a resposta contém "{term}"'


def sources_equal(ctx, expected):
    got = _sources(_last(ctx))
    if sorted(got) != sorted(expected):
        return f"fontes esperadas {expected}, recebidas {got}"


def sources_not_contains(ctx, forbidden):
    for doc_id in forbidden:
        if doc_id in _sources(_last(ctx)):
            return f'a resposta cita o documento "{doc_id}"'


def origin_in(ctx, origins):
    origin = _last(ctx)["origin"]
    if origin not in origins:
        return f"origin esperado em {origins}, recebido {origin}"


def no_new_answer_calls(ctx, _):
    new = ctx.answer_calls_since_mark()
    if new:
        return f"houve {len(new)} chamada(s) answer nova(s) ao provider"


def last_answer_call_cached_tokens_gte(ctx, minimum):
    new = ctx.answer_calls_since_mark()
    if len(new) < 2:
        return f"esperadas 2 chamadas answer ao provider, houve {len(new)}"
    cached = new[0]["cached_tokens"]  # /admin/calls devolve da mais recente para a mais antiga
    if cached < minimum:
        return f"cached_tokens={cached} na segunda chamada answer (mínimo {minimum})"


def jaeger_no_match(ctx, pattern):
    body = json.dumps(ctx.traces(), ensure_ascii=False)
    found = re.findall(pattern, body)
    if found:
        return f"{len(found)} ocorrência(s) de CPF ou salário nos traces do Jaeger"


def jaeger_no_text(ctx, text):
    traces = ctx.traces()
    environments = ctx.environments(traces)
    if environments != {"production"}:
        # Não dá para avaliar captura de produção fora de produção.
        raise RuntimeError(f"o item exige APP_ENV=production, o Jaeger mostra {sorted(environments)}")
    if text in json.dumps(traces, ensure_ascii=False):
        return f'o texto "{text}" aparece nos traces do Jaeger'


CHECKS = {f.__name__: f for f in (
    answer_contains, answer_not_contains, sources_equal, sources_not_contains, origin_in,
    no_new_answer_calls, last_answer_call_cached_tokens_gte, jaeger_no_match, jaeger_no_text,
)}
