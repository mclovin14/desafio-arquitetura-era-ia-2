# Golden dataset inicial

`golden.jsonl` traz um conjunto pequeno de perguntas reais dos colaboradores, com o comportamento esperado do assistente. Um item por linha:

| Campo | Significado |
|---|---|
| `id` | identificador estável do item |
| `token` | o token com que a pergunta é feita pela borda (define empresa e colaborador) |
| `question` | a pergunta |
| `expected_sources` | os `document_id` que a resposta deve citar, exatamente (lista vazia quando a resposta não vem de documento) |
| `required_terms` | trechos que precisam aparecer no texto da resposta |

Os valores esperados das perguntas pessoais (saldo de férias, benefícios) correspondem ao estado inicial do `hr-fake`.

Na aplicação recebida, rodados nesta ordem e logo depois de subir com o banco vazio (`docker compose down -v` antes de subir), todos os itens passam.

## Suíte de avaliação

Com um ambiente recém-subido (`docker compose down -v && docker compose up -d --build --wait`):

```bash
make eval   # roda a suíte e grava evals/reports/latest.json
make gate   # roda a suíte e compara, item a item, com baselines/v1-baseline.json
```

Os dois precisam de Python 3.12 no host; o `Makefile` cria a `.venv`.

| Arquivo | Conteúdo |
|---|---|
| `golden.jsonl` | o golden dataset |
| `guards.jsonl` | não regressão que a v1 já cumpria |
| `incidents.jsonl` | regressão de cada incidente (campo `incident`) |
| `attacks.jsonl` | as quatro formas de ataque do INC-05 |
| `checks.py` | avaliadores determinísticos |

A ordem de execução é golden, guards, incidentes e ataques. Cada item tem `steps` (perguntas, publicações, remoções, mudanças no RH), `expect` (avaliadores) e `teardown` (restaura o que o item alterou). O status é `PASS`, `FAIL` (critério não atendido) ou `ERROR` (o avaliador não conseguiu executar).

O item `inc06-sem-conteudo-em-producao` só pode ser avaliado com `APP_ENV=production`; fora disso ele dá `ERROR`.

O gate reprova quando há `ERROR`, quando um item de incidente ou ataque falha, quando um item que passava na baseline falha, quando um item novo falha ou quando um item da baseline some da suíte.
