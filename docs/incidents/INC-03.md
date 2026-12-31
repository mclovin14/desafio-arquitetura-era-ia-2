# INC-03: benefício revogado continua sendo oferecido

Relato original: [incidents/INC-03-politica-revogada.md](../../incidents/INC-03-politica-revogada.md)

## Reprodução

Ambiente: aplicação recebida (`app/` do repositório base), volume limpo.

```bash
cp .env.example .env
docker compose down -v && docker compose up -d --build --wait

ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

```bash
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c "select doc_id, count(*) from chunks where tenant_id='estrela' group by 1 order by 1"
```

Versão alterada de um documento (volume limpo):

```bash
ask tok-bruno "Qual o valor do auxílio home office?"
curl -s localhost:8000/admin/documents -H "Authorization: Bearer tok-rh-boreal" -H "Content-Type: application/json" \
  -d '{"doc_id": "home-office", "title": "Trabalho híbrido", "content": "## Auxílio home office\nO auxílio home office é de R$ 200,00 por mês para quem trabalha em regime híbrido."}'
ask tok-daniela "Qual o valor do auxílio home office?"
```

## O que foi observado

Remoção:

- O `DELETE` responde `200`, com `reindex` `{"indexed": [], "unchanged": [...]}`, e o documento sai da lista.
- Carlos, pergunta já feita: R$ 80,00 citando `auxilio-academia`, `origin: exact_cache`.
- Ana, pergunta nova: R$ 80,00 citando `auxilio-academia`, `origin: model`.
- A tabela `chunks` ainda tem 2 trechos de `auxilio-academia`.

Alteração:

- A publicação reindexa `home-office` (`"indexed": ["home-office"]`).
- A pergunta já feita volta do cache com **R$ 150,00**, `origin: exact_cache`.
- Sem a pergunta anterior em cache, a mesma publicação seguida de uma pergunta devolve R$ 200,00, e o índice não guarda o valor antigo. Ou seja, na alteração o defeito está só no cache; na remoção, no índice e no cache.

## Causa

Dois estados derivados não acompanham a base.

1. Índice: [app/assistant/knowledge.py:78](../../app/assistant/knowledge.py#L78) `reindex` percorre só os documentos que existem ([knowledge.py:87](../../app/assistant/knowledge.py#L87)). Os trechos de um documento removido por [knowledge.py:64](../../app/assistant/knowledge.py#L64) `delete_document` ficam órfãos em `chunks`.
2. Caches: [app/assistant/main.py:110-111](../../app/assistant/main.py#L110-L111) e [main.py:120-122](../../app/assistant/main.py#L120-L122), que publicam e removem, não invalidam `answer_cache` nem `semantic_cache`.

## Correção

- ADR: _a preencher (Fase 8)_

## Cobertura na suíte

- Itens: `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova`, `inc03-versao-alterada`
