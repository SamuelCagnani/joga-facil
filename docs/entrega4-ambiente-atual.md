# Entrega 4 — Ambiente atual em AWS

**Disciplina:** Sistemas Distribuídos  
**Apresentação:** 08/12/2026  
**Ambiente:** AWS gerenciada (`jogafacil-dev`)  
**Documento vigente:** este é o material atual da Entrega 4. A versão antiga em
EC2/Docker foi removida da documentação e do repositório.

## 1. Objetivo

Demonstrar, no ambiente atual, os três blocos da Entrega 4:

1. tolerância a falhas: detecção e recuperação;
2. segurança: criptografia, autenticação e autorização;
3. logs básicos e monitoramento.

A demonstração é **somente leitura**: não derruba tarefas, não altera o ECS e
não cria dados de negócio. As evidências de recuperação vêm de eventos reais já
registrados no ambiente atual.

## 2. Estado verificado em 07/12/2026

| Item | Valor de referência |
|---|---|
| Plataforma | `https://joga-facil.app.br` |
| API | `https://joga-facil.app.br/api` |
| Cluster ECS | `jogafacil-dev` |
| Serviços | user, court, match-1, match-2, match-3, notification |
| Líder do cluster | `match-3` |
| Termo atual | 17 |
| Partidas | 106 |
| Quadras | 3 |
| Alarmes CloudWatch | 14, todos em `OK` |
| Tabela DynamoDB | `jogafacil-dev-data` |
| Filas | `jogafacil-dev-notifications`, `...-notifications-dlq`, `...-audit` |
| Tópicos SNS | `jogafacil-dev-events`, `jogafacil-dev-alarms` |
| WAF | `jogafacil-dev-api` (escopo CloudFront) |
| CloudFront | `E1QH98PCB9685O` |
| Dashboard | `jogafacil-dev` no CloudWatch |

Os valores de líder, termo e contagem podem mudar; a demonstração lê o estado
em tempo de execução.

## 3. Arquitetura

```
navegador
   |
   | HTTPS (ACM/TLS 1.2+)
   v
CloudFront + WAF (rate limit + regras gerenciadas)
   |-- /        -> S3 (SPA React)
   |-- /api/*   -> API Gateway HTTP API -> VPC Link -> Cloud Map
                                      |
                                      v
                         ECS Fargate + Service Connect
            user-service | court-service | match-1/2/3 | notification
                                      |
                    DynamoDB (fonte de verdade; conditional writes; PITR; KMS)
                    SNS (eventos) -> SQS (notificações/auditoria/DLQ) -> SES
                    CloudWatch (logs, métricas, dashboard, alarmes)
                    Secrets Manager + KMS + IAM
```

## 4. Tolerância a falhas

### 4.1 Detecção

- healthcheck de container em todas as tarefas ECS, chamando `/health` a cada
  30 s, com 3 tentativas e `startPeriod` de 30 s;
- `/health` próprio em user, court, match-1/2/3 e notification;
- ECS service com **deployment circuit breaker** (`enable=true`,
  `rollback=true`, `BOUNDED_PERCENT=50`) e `minimumHealthyPercent=100`;
- alarmes CloudWatch para 5xx, fila acumulada, CPU e tarefas ausentes;
- heartbeat de 1 s e timeout de 3 s entre as réplicas do match-service;
- eleição Bully com `term`, quórum e sincronização de estado.

### 4.2 Recuperação — evidência real do ambiente atual

Não é necessário derrubar nada na apresentação. O ambiente já registra
recuperações reais no CloudWatch Logs e nos eventos do ECS:

- logs do match-service com `iniciando eleicao` e
  `sou o novo lider (termo ...)`;
- eventos do ECS com `has stopped 1 running tasks`, `has started 1 tasks` e
  `has reached a steady state`;
- `/naming` e `/cluster/status` mostram o líder e o termo atuais;
- as partidas continuam disponíveis no DynamoDB depois da recuperação.

Comandos de leitura usados na demonstração:

```bash
curl -s https://joga-facil.app.br/api/health/match
curl -s https://joga-facil.app.br/api/naming
curl -s https://joga-facil.app.br/api/cluster/status
aws ecs describe-services --cluster jogafacil-dev \
  --services jogafacil-dev-match-1 jogafacil-dev-match-2 jogafacil-dev-match-3
aws logs filter-log-events --log-group-name /ecs/jogafacil-dev/match-3 \
  --filter-pattern '"novo lider"' --max-items 5 --output json \
  | jq -r '.events[].message'
```

Leitura esperada: o serviço responde, o líder e o termo aparecem, e os eventos
mostram que o ECS recriou a tarefa e o cluster elegeu um novo líder.

### 4.3 Retry e circuit breaker

O match-service usa `resilience.py`:

- retry com backoff exponencial e jitter;
- circuit breaker com estados `closed`, `open` e `half-open`;
- timeouts explícitos;
- chamadas ao court-service protegidas pelo breaker.

Quando o court-service fica indisponível, a primeira chamada pode retornar
`503` após as tentativas; a seguinte falha rapidamente com o circuito aberto.
Os testes locais comprovam o mecanismo sem tocar no ambiente publicado:

```bash
cd match-service
../.venv/bin/python -m pytest \
  tests/test_resilience.py \
  tests/test_cluster.py \
  tests/test_security.py -q
```

### 4.4 Idempotência, consistência e estado

- `POST /matches` aceita `Idempotency-Key`; replay retorna `200` com a mesma
  partida;
- reservas usam `TransactWriteItems`/condições no DynamoDB para evitar
  double-booking;
- o DynamoDB é a fonte de verdade; o estado do cluster é um snapshot de
  coordenação, não a persistência dos dados;
- PITR está habilitado e o DynamoDB usa KMS;
- SNS/SQS com DLQ para falhas de consumo.

### 4.5 Limitações conhecidas

- o endpoint direto do API Gateway (`execute-api`) é público e não passa pelo
  WAF; o WAF protege o caminho via CloudFront;
- as tarefas ECS estão em sub-redes públicas com IP público, embora o security
  group restrinja a entrada; a evolução recomendada é sub-rede privada com VPC
  endpoints;
- o cluster Bully é didático; não substitui Raft/Paxos;
- não há autoscaling configurado; a recuperação é via ECS restart/circuit
  breaker e as réplicas fixas;
- não há teste de caos automatizado; as evidências são logs/eventos reais e
  testes locais.

## 5. Segurança

### 5.1 Criptografia

- HTTPS na borda com certificado ACM e TLS 1.2+ no CloudFront;
- API Gateway atrás do CloudFront;
- WAF com rate limit por IP e regras gerenciadas (Common e Known Bad Inputs);
- dados em repouso no DynamoDB com KMS;
- segredos no Secrets Manager injetados nas tarefas;
- comunicação interna na VPC isolada por security groups e Service Connect.
- **Não há mTLS interno**; o tráfego interno usa HTTP dentro da VPC.
- **Não há HSTS/CSP configurados no CloudFront** neste momento.

### 5.2 Autenticação

- cadastro local com e-mail e senha; senha com bcrypt;
- verificação de e-mail por código de 6 dígitos (SES), hash bcrypt, validade de
  15 min, 5 tentativas e cooldown de 60 s;
- login com JWT HS256: `sub`, `email`, `name`, `role`, `ver`, `iat`, `exp`,
  `jti`, `iss` e `aud`; expiração de 1 h;
- OAuth Google com Authorization Code + PKCE, state, nonce e cookie
  `HttpOnly`/`Secure`/`SameSite=Lax`;
- reset de senha por código e invalidação de tokens antigos com
  `token_version`;
- `401` sem token ou com token inválido.

### 5.3 Autorização

| Operação | Regra atual |
|---|---|
| Cadastro público | cria `PLAYER`; cadastro de dono cria `OWNER` |
| Login | e-mail/senha ou Google |
| Listar/alterar usuários, verificar e-mail | `ADMIN` |
| Criar/editar/excluir quadra e estabelecimento | `OWNER`/`ADMIN` |
| Criar partida | qualquer usuário autenticado (`PLAYER`, `ORGANIZER`, `OWNER`, `ADMIN`) |
| Entrar/sair de partida | usuário autenticado |
| Cancelar partida | organizador, dono da quadra ou `ADMIN` |
| Leituras públicas | quadras, estabelecimentos e partidas |

O `403` é usado quando o papel não permite a operação. Endpoints internos
(`/internal/*`) exigem `X-Internal-Token` e não são expostos no API Gateway.

### 5.4 Segredos, IAM e KMS

- Secrets Manager: `jogafacil-dev/jwt_secret`,
  `jogafacil-dev/internal_token`, `jogafacil-dev/google_oauth`;
- task roles do ECS com permissões específicas para DynamoDB, SNS, SQS, SES e
  Secrets Manager;
- KMS no DynamoDB;
- variáveis sensíveis não aparecem no frontend.

### 5.5 Limitações conhecidas

- contas de demonstração (incluindo ADMIN) estão documentadas no README; são
  apenas para a disciplina e não devem existir em produção;
- o endpoint direto do API Gateway não passa pelo WAF;
- sem HSTS/CSP no CloudFront;
- HTTP interno na VPC (sem mTLS);
- sem MFA/passwordless (backlog);
- sem rotação automática de segredos.

## 6. Logs e monitoramento

### 6.1 Logs

- CloudWatch Logs por serviço (`/ecs/jogafacil-dev/user`, `court`,
  `match-1/2/3`, `notification`);
- logs JSON com `timestamp`, `level`, `service`, `node`, `logger`,
  `request_id`, `method`, `path`, `status` e `latency_ms`;
- `X-Request-ID` devolvido ao cliente;
- eventos de eleição, replicação e falha no match-service.

### 6.2 Métricas, dashboard e alarmes

- CloudWatch dashboard `jogafacil-dev` com API Gateway, SQS e CPU dos serviços;
- 14 alarmes: 5xx, fila de notificações, CPU e tarefas ausentes por serviço;
- SNS `jogafacil-dev-alarms` para notificações dos alarmes;
- filas SQS de notificações, DLQ e auditoria;
- métricas Prometheus existem no código (`/metrics`), mas a coleta oficial do
  ambiente é CloudWatch; não há Prometheus/Grafana no ambiente atual;
- não há tracing distribuído nem SLO formal neste momento.

## 7. Testes e evidências

| Item | Resultado atual |
|---|---|
| Backend | 181 testes passando |
| E2E Playwright | 22/22 |
| Lint | ruff sem erros |
| Terraform | `terraform validate` OK |
| CI | GitHub Actions verde |
| Deploy | workflow OIDC concluído |
| Recuperação | evidências de eleição/restart no CloudWatch e ECS |
| Segurança | 401/403, JWT, OAuth, verificação de e-mail, Secrets/KMS |

Links:

- CI: `.github/workflows/ci.yml`
- Deploy: `.github/workflows/deploy.yml`
- E2E: `.github/workflows/e2e.yml`
- Relatório: `RELATORIO-FINAL.md`
- Checklist: `CHECKLIST-FINAL.md`

## 8. Roteiro da apresentação

O roteiro didático completo, com falas, comandos e fallback, está em
[`docs/roteiro-entrega4.md`](roteiro-entrega4.md).

## 9. Evolução recomendada

- restringir o endpoint direto do API Gateway ao CloudFront;
- HSTS/CSP e headers de segurança no CloudFront;
- mTLS ou TLS interno entre serviços;
- tracing/OTel e coleta das métricas Prometheus;
- alarme de DLQ, WAF logs e AWS Budgets;
- autoscaling, staging e testes de carga;
- MFA/passwordless, LGPD e termos/privacidade;
- pagamentos, reserva privada e notificações in-app/WhatsApp.
