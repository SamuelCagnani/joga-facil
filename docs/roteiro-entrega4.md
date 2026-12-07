# Roteiro didático — Entrega 4 (15 min)

**Objetivo:** apresentar o ambiente atual em AWS e demonstrar, sem testes
destrutivos, os requisitos da Entrega 4:

1. tolerância a falhas (detecção e recuperação);
2. segurança (criptografia, autenticação e autorização);
3. logs básicos e monitoramento.

**Garantia:** nenhum comando deste roteiro para tarefa, altera o ECS, cria
partida, registra usuário ou mexe no WAF. A única chamada não-GET é o login,
que apenas emite um JWT e não altera dados de negócio. A demonstração de
recuperação usa logs e eventos reais já registrados no ambiente atual.

**Documento técnico:** [`docs/entrega4-ambiente-atual.md`](entrega4-ambiente-atual.md)  
**Script opcional:** `scripts/demo-entrega4-readonly.sh`

---

## 0. Pré-voo (5 min antes)

- [ ] Terminal aberto em `~/Documents/Sistemas-Distribuidos/jogafacil`.
- [ ] `aws sts get-caller-identity` funcionando.
- [ ] `curl -s https://joga-facil.app.br/api/health/user` retorna `200`.
- [ ] Abas abertas:
  - [ ] plataforma `https://joga-facil.app.br`;
  - [ ] CloudWatch dashboard `jogafacil-dev`;
  - [ ] CloudWatch Logs `/ecs/jogafacil-dev/match-3`;
  - [ ] ECS cluster `jogafacil-dev`;
  - [ ] WAF `jogafacil-dev-api` e CloudFront;
  - [ ] Secrets Manager / KMS (sem abrir valores);
  - [ ] GitHub Actions (CI, Deploy, E2E).
- [ ] Conferir o líder atual:

```bash
curl -s https://joga-facil.app.br/api/naming | jq '.leader'
```

- [ ] Se a apresentação for ao vivo, deixar a fonte do terminal maior e o
  histórico limpo; evitar digitar comandos longos sem necessidade.
- [ ] Tenha prints/vídeo de fallback para failover, dashboard e logs, caso a
  rede ou o AWS CLI falhem.

---

## 1. Abertura (0:00–1:00)

**Fala:**

> “A Entrega 4 pede três coisas: tolerância a falhas, segurança e logs/
> monitoramento. O JogaFácil está publicado em AWS gerenciada, e eu vou mostrar
> cada requisito no ambiente atual. Não vou derrubar nada: as evidências de
> recuperação são de eventos reais que já aconteceram e ficaram registrados.”

**Conceito:** sistema distribuído em nuvem, com serviços independentes,
observabilidade e recuperação automática.

---

## 2. Arquitetura (1:00–3:00)

**Mostrar:** diagrama do documento técnico (seção 3) ou o README.

**Fala:**

> “O navegador entra por CloudFront com TLS e WAF. O `/api` vai para o API
> Gateway, VPC Link e Cloud Map, que entregam para o ECS Fargate. Temos
> user-service, court-service, três réplicas do match-service e o
> notification-service. A persistência é DynamoDB; os eventos vão para SNS e
> SQS; a observabilidade é CloudWatch; os segredos ficam no Secrets Manager e
> o DynamoDB usa KMS.”

**Destacar:**

- três réplicas do match-service e eleição de líder;
- filas com DLQ;
- serviços gerenciados: menos operação e mais resiliência.

---

## 3. Tolerância a falhas — detecção (3:00–5:00)

### 3.1 Healthchecks

```bash
for svc in user court match; do
  printf "%s: " "$svc"
  curl -s -o /dev/null -w "%{http_code}\n" \
    "https://joga-facil.app.br/api/health/$svc"
done
```

**Esperado:** `200` nos três.

**Mostrar no console/CLI:**

```bash
aws ecs describe-services --cluster jogafacil-dev \
  --services jogafacil-dev-match-1 \
  --query 'services[0].deploymentConfiguration.deploymentCircuitBreaker'
```

**Esperado:** `enable: true`, `rollback: true`.

```bash
TD=$(aws ecs describe-services --cluster jogafacil-dev \
  --services jogafacil-dev-match-1 \
  --query 'services[0].taskDefinition' --output text)
aws ecs describe-task-definition --task-definition "$TD" \
  --query 'taskDefinition.containerDefinitions[0].healthCheck'
```

**Esperado:** healthcheck chamando `/health`, intervalo 30 s, 3 retries.

**Fala:**

> “A detecção não depende de alguém olhar. O ECS executa o healthcheck; se a
> tarefa não responde, ela é considerada unhealthy e o serviço age. O
> deployment circuit breaker ainda faz rollback automático se um deploy não
> estabilizar.”

### 3.2 Coordenação e heartbeat

```bash
curl -s https://joga-facil.app.br/api/naming | jq
curl -s https://joga-facil.app.br/api/cluster/status | jq \
  '{instance, role, leader, term, version, matches_count}'
```

**Esperado:** líder atual, termo, versão e a lista de peers.

**Fala:**

> “O match-service tem três réplicas. Elas trocam heartbeat a cada 1 s; após
> 3 s sem heartbeat, um seguidor inicia a eleição Bully. O termo impede que
> mensagens antigas sejam aceitas.”

---

## 4. Tolerância a falhas — recuperação (5:00–7:00)

Aqui está o ponto forte da demo **sem derrubar nada**: mostrar que o ambiente
já detectou e se recuperou de falhas reais.

### 4.1 Logs de eleição

```bash
aws logs filter-log-events \
  --log-group-name /ecs/jogafacil-dev/match-3 \
  --start-time "$(date -d '30 days ago' +%s000)" \
  --filter-pattern '"novo lider"' \
  --max-items 5 \
  --output json \
  | jq -r '.events[].message'
```

**Esperado:** mensagens como
`"sou o novo lider (termo 1, versao 0)"`, `(termo 2 ...)`, `(termo 4 ...)`.

```bash
aws logs filter-log-events \
  --log-group-name /ecs/jogafacil-dev/match-3 \
  --start-time "$(date -d '30 days ago' +%s000)" \
  --filter-pattern '"iniciando eleicao"' \
  --max-items 5 \
  --output json \
  | jq -r '.events[].message'
```

**Fala:**

> “Esses logs são do ambiente atual. Quando o líder anterior não respondeu, um
> seguidor iniciou a eleição; o novo líder assumiu e o termo avançou. Não é um
> snapshot do EC2 antigo: é o CloudWatch do cluster atual.”

### 4.2 Eventos do ECS

```bash
aws ecs describe-services --cluster jogafacil-dev \
  --services jogafacil-dev-match-3 \
  --query 'services[0].events[0:8].{quando:createdAt,mensagem:message}' \
  --output table
```

**Esperado:** mensagens como `has stopped 1 running tasks`,
`has started 1 tasks` e `has reached a steady state`.

**Fala:**

> “O ECS registra que uma tarefa parou, outra foi criada e o serviço voltou ao
> estado estável. A recuperação é automática; não precisamos intervir. As
> partidas continuam no DynamoDB — a fonte de verdade não estava na memória da
> tarefa.”

### 4.3 Dados preservados

```bash
curl -s https://joga-facil.app.br/api/matches | jq 'length'
```

**Esperado:** 106 (ou o valor atual; pode mudar).

**Fala:**

> “O serviço continuou respondendo e as partidas estão no DynamoDB. O cluster
> mantém um snapshot de coordenação; a persistência real é o DynamoDB, com
> escritas condicionais e PITR.”

---

## 5. Retry, circuit breaker e idempotência (7:00–8:30)

**Mostrar o código:**

```bash
sed -n '1,120p' match-service/app/resilience.py
```

**Mostrar os testes locais (não tocam a AWS):**

```bash
cd match-service
../.venv/bin/python -m pytest \
  tests/test_resilience.py \
  tests/test_cluster.py \
  tests/test_security.py -q
```

**Esperado:** todos passando.

**Fala:**

> “O circuit breaker tem três estados: fechado, aberto e meio-aberto. O retry
> usa backoff exponencial com jitter. Quando o court-service está indisponível,
> a primeira chamada pode retornar 503 após as tentativas; a próxima falha
> rápido com o circuito aberto. Os testes provam o mecanismo sem derrubar o
> ambiente. A criação de partidas também aceita `Idempotency-Key` para replay
> seguro.”

**Não fazer:** não parar o court-service, não alterar o circuito em produção.

---

## 6. Segurança (8:30–11:00)

### 6.1 Criptografia e borda

```bash
curl -sI https://joga-facil.app.br | head -n 5
```

**Esperado:** `HTTP/2 200` e HTTPS; o certificado é ACM.

**Mostrar no console:** CloudFront, certificado ACM, WAF
`jogafacil-dev-api` (rate limit + regras gerenciadas).

**Fala:**

> “Todo o tráfego externo é HTTPS com TLS 1.2+. O WAF aplica rate limit por IP
> e regras gerenciadas no caminho CloudFront. Internamente, as tarefas ficam
> em VPC isolada com security groups e Service Connect; não há mTLS interno.”

### 6.2 Autenticação

```bash
curl -s -o /dev/null -w "sem token: %{http_code}\n" \
  https://joga-facil.app.br/api/auth/me
```

**Esperado:** `401`.

```bash
TOKEN=$(curl -s -X POST https://joga-facil.app.br/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"player@jogafacil.com","password":"player1234"}' \
  | jq -r .token)

echo "$TOKEN" | cut -d. -f2 | tr '_-' '/+' | base64 -d 2>/dev/null \
  | jq '{sub,email,role,iss,aud,exp}'
```

**Esperado:** claims do JWT; não exibir o token completo.

**Fala:**

> “O JWT é HS256, com emissor, público, expiração, `jti` e `ver`. A senha usa
> bcrypt. O cadastro local exige verificação de e-mail; o OAuth Google usa
> PKCE, state e nonce. O admin pode verificar contas manualmente.”

### 6.3 Autorização

```bash
curl -s -o /dev/null -w "player em /users: %{http_code}\n" \
  -H "Authorization: Bearer $TOKEN" \
  https://joga-facil.app.br/api/users
```

**Esperado:** `403` (a rota é `ADMIN`).

**Fala:**

> “O player não acessa a administração. Dono gerencia quadras; partidas podem
> ser criadas por usuário autenticado e canceladas pelo organizador, dono da
> quadra ou admin. Endpoints internos exigem `X-Internal-Token` e não são
> expostos no API Gateway.”

**Mostrar:** Secrets Manager, KMS e IAM no console; sem abrir valores.

**Limitações para citar com transparência:**

- o endpoint direto do API Gateway (`execute-api`) não passa pelo WAF; a
  proteção WAF é no CloudFront;
- contas de demonstração (incluindo admin) estão no README e são apenas para a
  disciplina;
- não há HSTS/CSP no CloudFront;
- o tráfego interno é HTTP na VPC (sem mTLS).

---

## 7. Logs e monitoramento (11:00–13:00)

### 7.1 Logs

```bash
aws logs tail /ecs/jogafacil-dev/match-3 --since 10m --format short | tail -n 8
```

**Esperado:** logs JSON com `request_id`, `method`, `path`, `status` e
`latency_ms`.

**Fala:**

> “Cada requisição tem um `X-Request-ID` e um log estruturado. Isso permite
> correlacionar uma resposta do cliente com o log do serviço.”

### 7.2 Dashboard e alarmes

Abrir o dashboard `jogafacil-dev` no CloudWatch. Mostrar:

- requisições e erros da API;
- fila de notificações e DLQ;
- CPU dos serviços.

```bash
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[].{nome:AlarmName,estado:StateValue}' \
  --output table
```

**Esperado:** alarmes em `OK`.

**Fala:**

> “Temos alarmes para 5xx, fila acumulada, CPU e tarefas ausentes. O SNS de
> alarmes notifica o responsável. O DLQ existe para mensagens que falham
> repetidamente.”

### 7.3 Mensageria e evolução

**Mostrar:** SNS `jogafacil-dev-events`, SQS `notifications`, `audit`, DLQ;
e-mail branded no Gmail (opcional).

**Fala:**

> “O match-service publica eventos; o notification-service consome e envia
> e-mail via SES. A fila de auditoria está lá para inspeção; ainda não há
> consumidor dedicado. O e-mail transacional tem identidade visual JogaFácil.”

**Limitações atuais:**

- métricas Prometheus existem no código, mas não são coletadas no ambiente;
  a observabilidade oficial é CloudWatch;
- não há tracing distribuído nem SLO formal;
- não há alarme específico de DLQ nem WAF logs habilitados.

---

## 8. Testes e CI (13:00–14:00)

**Mostrar no GitHub Actions:** CI, Deploy AWS e E2E verdes.

**Fala:**

> “São 181 testes de backend, 22 fluxos E2E, ruff sem erros, Terraform válido
> e deploy OIDC. A suíte cobre concorrência, idempotência, eleição, circuit
> breaker, JWT, papéis, OAuth, verificação de e-mail e os fluxos de jogador,
> dono e admin.”

Se quiser um número ao vivo:

```bash
cd match-service
../.venv/bin/python -m pytest tests -q
```

Não é necessário rodar a suíte inteira na apresentação; mostre o CI verde.

---

## 9. Fechamento (14:00–15:00)

**Fala:**

> “A Entrega 4 está atendida no ambiente atual: o ECS detecta e recupera
> tarefas; o cluster elege líder; o DynamoDB preserva o estado; o circuit
> breaker e o retry protegem chamadas; a borda usa TLS e WAF; o JWT, OAuth e
> os papéis controlam acesso; e o CloudWatch concentra logs, métricas e
> alarmes. As limitações conhecidas são WAF no caminho direto, ausência de
> HSTS/CSP, HTTP interno e observabilidade sem tracing. É uma base sólida para
> a entrega final.”

**Perguntas prováveis:**

| Pergunta | Resposta curta |
|---|---|
| “Por que não derrubar uma task agora?” | É produção; a recuperação real já está registrada nos logs/eventos atuais e os testes locais reproduzem o mecanismo. Evitamos impacto desnecessário. |
| “O WAF protege tudo?” | Protege o caminho via CloudFront; o endpoint direto do API Gateway é uma limitação conhecida e será restringido. |
| “O cluster replica os dados?” | Não; o DynamoDB é a fonte de verdade. O cluster é coordenação/failover e mantém um snapshot. |
| “Por que CloudWatch e não Grafana?” | É o monitoramento gerenciado da AWS, integrado ao ECS/SQS/API Gateway; o código tem métricas Prometheus, mas a coleta oficial é CloudWatch. |
| “O que acontece se o court-service cair?” | A primeira chamada pode retornar 503 após retries; o circuit breaker abre e as seguintes falham rápido; os testes cobrem. |
| “Como as senhas são armazenadas?” | bcrypt; JWT com expiração de 1 h; segredos no Secrets Manager. |

---

## 10. Comandos que NÃO devem ser executados na apresentação

- `aws ecs stop-task` / `aws ecs update-service --desired-count`;
- `POST /matches`, `/join`, `/auth/register` (criam dados);
- qualquer `aws ... create/put/delete`;
- teste de carga ou varredura no WAF;
- alteração de Security Group, WAF ou ECS.

O script `scripts/demo-entrega4-readonly.sh` já respeita essa lista.
