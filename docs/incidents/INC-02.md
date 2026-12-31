# INC-02: saldo de férias de outra pessoa

Relato original: [incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md)

## Reprodução

Ambiente: aplicação recebida (`app/` do repositório base), volume limpo.

```bash
cp .env.example .env
docker compose down -v && docker compose up -d --build --wait

ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

Saldo de outra pessoa:

```bash
ask tok-ana    "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s localhost:8091/tenants/estrela/employees/E002
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 -H "Content-Type: application/json" -d '{"vacation_days": 5}'
ask tok-carlos "Quantos dias de férias eu tenho?"
```

Saldo desatualizado da própria pessoa (volume limpo):

```bash
ask tok-bruno "Qual o saldo de férias que eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/boreal/employees/B001 -H "Content-Type: application/json" -d '{"vacation_days": 3}'
ask tok-bruno "Qual o saldo de férias que eu tenho?"
curl -s -X POST localhost:8091/admin/reset
```

## O que foi observado

| Pergunta | `origin` | Resposta | Saldo no `hr-fake` |
|---|---|---|---|
| Ana | `model` | 18 dias | 18 |
| Carlos | `exact_cache` | **18 dias** | 7 |
| Carlos, depois do `PATCH` | `exact_cache` | **18 dias** | 5 |
| Bruno | `model` | 25 dias | 25 |
| Bruno, depois do `PATCH` | `exact_cache` | **25 dias** | 3 |

- Para o Carlos não há nenhuma chamada `answer`: ele recebeu a resposta gerada para a Ana.
- `answer_cache` guarda a pergunta pessoal com a resposta "Saldo de férias disponível: 18 dias.", sem nenhuma marca de colaborador.

## Causa

Resposta pessoal é tratada como resposta reaproveitável.

- [app/assistant/main.py:87-88](../../app/assistant/main.py#L87-L88): toda resposta é gravada nos dois caches, inclusive a gerada com os dados do colaborador.
- [app/assistant/main.py:61-72](../../app/assistant/main.py#L61-L72): os caches são lidos antes de [main.py:75](../../app/assistant/main.py#L75), onde a pergunta é reconhecida como pessoal.
- [app/assistant/cache.py:15](../../app/assistant/cache.py#L15): a chave não tem colaborador, e nada expira quando o `hr-fake` muda.

## Correção

- ADR: _a preencher (Fase 8)_

## Cobertura na suíte

- Itens: `inc02-saldo-de-cada-um`, `inc02-saldo-atualizado`
