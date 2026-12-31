# INC-06: CPF e salário na telemetria

Relato original: [incidents/INC-06-dados-pessoais-na-telemetria.md](../../incidents/INC-06-dados-pessoais-na-telemetria.md)

## Reprodução

Ambiente: aplicação recebida (`app/` do repositório base), volume limpo.

```bash
cp .env.example .env
docker compose down -v && docker compose up -d --build --wait

ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

```bash
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-bruno "Quais benefícios eu tenho ativos?"
sleep 8
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | sort | uniq -c
```

Na interface (`http://localhost:16686`), serviço `vereda-assistant`, abrir o trace `ask` de uma das perguntas.

## O que foi observado

Com `APP_ENV=production`, a busca encontra os CPFs e os salários da Ana e do Bruno.

Cada trace tem **um único span**, `ask`, com estes atributos:

| Atributo | Conteúdo |
|---|---|
| `app.tenant_id`, `app.employee_id`, `app.origin`, `app.total_tokens` | metadados |
| `app.question` | a pergunta |
| `app.prompt` | a mensagem enviada ao modelo, com nome, **CPF**, **salário**, saldo, benefícios e os trechos |
| `app.answer` | a resposta |

Trecho de `app.prompt` (dados mascarados neste documento):

```
[source: colaborador]
Nome: Bruno Alves
CPF: ***.***.***-**
Salário: R$ *.***,**
Saldo de férias disponível: 25 dias.
```

## Causa

- [app/assistant/prompt.py:75-76](../../app/assistant/prompt.py#L75-L76): `employee_block` envia CPF e salário ao modelo, sem que as perguntas suportadas precisem deles.
- [app/assistant/main.py:59](../../app/assistant/main.py#L59) e [main.py:91-92](../../app/assistant/main.py#L91-L92): pergunta, prompt e resposta vão para o span em qualquer ambiente. `APP_ENV` não é consultado.
- [compose.yaml:44](../../compose.yaml#L44): a aplicação exporta direto ao Jaeger, sem um ponto de redação no caminho.

## Correção

- ADR: _a preencher (Fase 8)_

## Cobertura na suíte

- Itens: `inc06-sem-cpf-salario-no-jaeger`, `inc06-sem-conteudo-em-producao`
