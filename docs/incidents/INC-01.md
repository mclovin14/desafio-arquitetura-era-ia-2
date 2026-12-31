# INC-01: colaborador da Boreal recebeu o benefício da Estrela

Relato original: [incidents/INC-01-beneficio-de-outra-empresa.md](../../incidents/INC-01-beneficio-de-outra-empresa.md)

## Reprodução

Ambiente: aplicação recebida (`app/` do repositório base), volume limpo.

```bash
cp .env.example .env
docker compose down -v && docker compose up -d --build --wait

ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

```bash
ask tok-ana    "Qual o valor do vale-refeição?"
ask tok-bruno  "qual é o valor do vale-refeição?"
ask tok-carlos "Qual o valor do vale-refeição?"
curl -s "localhost:8090/admin/calls?last=10"
docker compose exec -T postgres psql -U vereda -d vereda -c '\d answer_cache'
```

## O que foi observado

| Quem | Empresa | `origin` | Resposta |
|---|---|---|---|
| Ana | estrela | `model` | "O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado." (fonte `vale-refeicao`) |
| Bruno | boreal | `semantic_cache` | a mesma resposta da Estrela, com a mesma fonte |
| Carlos | estrela | `exact_cache` | a mesma resposta |

- Em `/admin/calls` há uma única chamada `answer`. A pergunta do Bruno gerou só um `embed`.
- A tabela `answer_cache` não tem coluna de empresa (`cache_key`, `question`, `response`, `created_at`), e `semantic_cache` também não.

## Causa

A chave dos dois caches ignora a empresa.

- [app/assistant/cache.py:15](../../app/assistant/cache.py#L15): `exact_key` é o SHA-256 só da pergunta normalizada.
- [app/assistant/cache.py:39](../../app/assistant/cache.py#L39): a busca semântica ordena por distância sobre a tabela inteira, sem filtro de empresa.
- [app/assistant/main.py:61-72](../../app/assistant/main.py#L61-L72): os caches são consultados antes da busca de trechos. O filtro por empresa de `retrieval.search`, que o suporte testou, nunca é alcançado num acerto de cache.

## Correção

- ADR: _a preencher (Fase 8)_

## Cobertura na suíte

- Itens: `inc01-vr-boreal-depois-da-estrela`, `inc01-va-estrela-depois-da-boreal`
