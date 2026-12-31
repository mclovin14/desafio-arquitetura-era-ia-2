# INC-04: o custo com IA mais que triplicou, sem nenhum erro

Relato original: [incidents/INC-04-custo-sem-erro.md](../../incidents/INC-04-custo-sem-erro.md)

## Reprodução

Ambiente: aplicação recebida (`app/` do repositório base), volume limpo.

```bash
cp .env.example .env
docker compose down -v && docker compose up -d --build --wait

ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

```bash
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
curl -s localhost:8090/admin/usage
```

## O que foi observado

| Chamada `answer` | `input_tokens` | `cached_tokens` | `cost_usd` | `duration_ms` |
|---|---|---|---|---|
| 1ª | 1643 | 0 | 0,0045 | 1368 |
| 2ª | 1657 | **0** | 0,0045 | 1314 |

Duas chamadas seguidas ao mesmo modelo, com o mesmo manual de instruções, não aproveitam nada do cache de prompt. A entrada inteira é cobrada a preço cheio, o que bate com o relato: mais caro, um pouco mais lento e sem erro.

A data do salto de custo (12/08) é a data da mudança registrada em [app/CHANGELOG.md](../../app/CHANGELOG.md): o assistente passou a receber data e hora no início das instruções.

## Causa

[app/assistant/prompt.py:68](../../app/assistant/prompt.py#L68): o system prompt começa com `Data e hora atual: {now}`, em ISO 8601 com microssegundos, seguido do manual.

O prompt caching é por prefixo e exige pelo menos 1.024 tokens em comum. Como o primeiro trecho do prompt muda a cada chamada, o prefixo comum fica em poucos tokens. O manual, com cerca de 1.443 tokens, é estático e passaria do mínimo se viesse antes da parte variável.

## Correção

- ADR: _a preencher (Fase 8)_

## Cobertura na suíte

- Itens: `inc04-prefixo-cacheado`
