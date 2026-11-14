# Entrega 4 — Tolerância a Falhas, Segurança e Observabilidade

## 1. Visão geral

A Entrega 4 evolui o JogaFácil para um sistema resiliente, seguro e observável, sem
quebrar os mecanismos de coordenação, nomeação e consistência da Entrega 3.

Principais adições:

- persistência atômica do estado em disco;
- healthchecks, restart automático e limites de memória;
- replicação em duas fases (prepare/commit) com termo;
- idempotência na criação de partidas;
- retry com backoff e circuit breaker;
- `user-service` com cadastro, login, JWT e papéis;
- autorização por papel nas escritas;
- TLS externo com DuckDNS + Let's Encrypt;
- proteção dos endpoints internos;
- logs JSON, métricas Prometheus, dashboard e alarmes no Grafana.

## 2. Requisitos atendidos

| Requisito da entrega | Implementação |
| -------------------- | ------------- |
| Detecção de falhas | Healthchecks, heartbeat, timeout de líder e circuit breaker |
| Recuperação automática | `restart: unless-stopped`, nova eleição e sincronização de estado |
| Continuidade do serviço | Nginx com upstream e failover; réplicas do match-service |
| Preservação do estado | Volumes Docker com escrita atômica e backup `.bak` |
| Operação interrompida | Prepare/commit, termo e idempotência |
| Criptografia | TLS 1.2/1.3 no nginx, HSTS e headers de segurança |
| Autenticação | `user-service` com bcrypt e JWT |
| Autorização | Papéis `PLAYER`, `ORGANIZER`, `OWNER` e `ADMIN` |
| Logs básicos | Logs JSON com `request_id`, latência e status |
| Monitoramento | Métricas Prometheus, dashboard Grafana e alarmes |

## 3. Arquitetura

```
navegador
   |
   | HTTPS 443 (DuckDNS + Let's Encrypt)
   v
nginx
   |-- /auth, /users  -> user-service (SQLite + JWT)
   |-- /courts        -> court-service (JSON persistido)
   |-- /matches       -> match-1 | match-2 | match-3
   |-- /cluster       -> match-1 | match-2 | match-3
   |-- /naming        -> match-1 | match-2 | match-3
   |-- /replicaN/     -> match-N

match-1/2/3
   |-- eleicao Bully + heartbeat
   |-- prepare/commit + termo
   |-- estado em volume Docker

Prometheus -> /metrics dos servicos
Grafana    -> dashboard e alarmes
```

## 4. Diretrizes de implementação

- Stack madura e simples: FastAPI síncrono, `requests`, PyJWT, bcrypt, sqlite3,
  logging da stdlib e prometheus_client.
- Domínio em português e termos técnicos em inglês.
- Sem comentários ou docstrings no código; a lógica é explicada nesta documentação.
- Arquivos e funções curtos, sem DDD, hexagonal, CQRS, ORM ou injeção de dependência.
- Robustez concentrada em validação, testes, tratamento de erro e persistência atômica.

## 5. Tolerância a falhas

### 5.1 Healthchecks e restart

Todos os serviços do `docker-compose.yml` têm:

- `healthcheck` chamando `/health` (ou `/` no nginx);
- `restart: unless-stopped`;
- `depends_on` com `condition: service_healthy` quando necessário;
- limites de memória compatíveis com a `t3.small`.

Resultado observado:

```
jogafacil-court-service-1   Up (healthy)
jogafacil-match-1-1         Up (healthy)
jogafacil-match-2-1         Up (healthy)
jogafacil-match-3-1         Up (healthy)
jogafacil-user-service-1    Up (healthy)
jogafacil-frontend-1        Up (healthy)
jogafacil-prometheus-1      Up
jogafacil-grafana-1         Up
```

### 5.2 Persistência

- `match-service`: `/data/state.json` com `version`, `term`, `matches` e `idempotency`.
- `court-service`: `/data/courts.json`.
- `user-service`: `/data/users.db` com SQLite em modo WAL.

A escrita usa arquivo temporário, `fsync` e `os.replace`. O arquivo anterior vira
`.bak`; se o principal estiver corrompido, a leitura usa o backup.

Teste observado:

```
antes do restart:  version 4, matches 4
docker compose restart match-1
depois do restart: version 4, matches 4
```

### 5.3 Prepare/commit e termo

Fluxo de uma escrita:

1. O líder valida o conflito de horário.
2. Envia `POST /internal/prepare` com `term`, `version` e `matches`.
3. Se a maioria preparar, o líder aplica e persiste localmente.
4. Envia `POST /internal/commit` e conta os ACKs.
5. Só responde `201` se a maioria confirmar o commit.
6. Se não houver maioria, envia `/internal/abort` e responde `503`.

Cada eleição incrementa o `term`. Mensagens com termo antigo são rejeitadas. Um novo
líder descarta pendências antigas e adota apenas o estado confirmado.

Teste sem quórum observado:

```
POST /matches -> HTTP 503
{"detail":"Sem quorum para preparar a replicacao da partida"}
version permaneceu 3 nas tres replicas
```

### 5.4 Idempotência

`POST /matches` aceita o header `Idempotency-Key`. Se a chave já foi confirmada, a
resposta é `200` com o mesmo recurso e o header `Idempotent-Replay: true`.

Teste observado:

```
primeira escrita: HTTP 201
replay:          HTTP 200
mesmo id nas duas respostas
```

### 5.5 Retry e circuit breaker

O módulo `resilience.py` implementa:

- retry com backoff exponencial e jitter;
- circuit breaker com estados `closed`, `open` e `half-open`;
- timeouts explícitos.

As chamadas do `match-service` ao `court-service` usam o breaker. Quando o
`court-service` fica indisponível, o circuito abre e as requisições retornam `503`
rapidamente.

### 5.6 Failover

- Heartbeat do líder a cada 1 segundo.
- Após 3 segundos sem heartbeat, um seguidor inicia eleição.
- O nó de maior ID vivo vence.
- Ao virar líder, o nó incrementa o termo e puxa o estado confirmado de maior versão.

Teste observado:

```
lider match-3 derrubado
match-2 assume
match-3 volta e sincroniza
versao igual nas tres replicas
```

## 6. Segurança

### 6.1 user-service

Endpoints:

| Método | Rota | Acesso |
| ------ | ---- | ------ |
| POST | `/auth/register` | público, cria `PLAYER` |
| POST | `/auth/login` | público |
| GET | `/auth/me` | autenticado |
| GET | `/users` | `ADMIN` |
| PATCH | `/users/{id}/role` | `ADMIN` |

- Senhas com bcrypt (custo 12).
- Mínimo de 8 caracteres e máximo de 72 bytes.
- JWT `HS256` com `sub`, `email`, `role`, `iat`, `exp`, `jti`, `iss` e `aud`.
- Expiração de 1 hora.
- Registro público não permite escolher papel.

### 6.2 Autorização

| Operação | Papéis |
| -------- | ------ |
| Criar/apagar quadra | `OWNER`, `ADMIN` |
| Criar/apagar partida | `ORGANIZER`, `ADMIN` |
| Listar usuários e alterar papéis | `ADMIN` |
| Pausar replicação | `ADMIN` |
| Leituras públicas | todos |

Testes observados:

```
GET /auth/me sem token              -> 401
POST /courts sem token              -> 401
POST /courts como PLAYER            -> 403
POST /courts como OWNER             -> 201
POST /matches como PLAYER           -> 403
POST /matches como ORGANIZER        -> 201
```

### 6.3 TLS

- Nginx com certificado Let's Encrypt via DuckDNS.
- HTTP na porta 80 apenas para o desafio ACME e redirect para HTTPS.
- TLS 1.2/1.3.
- HSTS, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` e CSP.
- `server_tokens off`.
- Rate limit nas rotas de autenticação.

Scripts:

- `scripts/init-letsencrypt.sh` — emite o certificado e ativa o override de TLS.
- `scripts/renew-cert.sh` — renova e recarrega o nginx.

O certificado real depende do subdomínio DuckDNS apontar para o Elastic IP
`35.170.97.213`.

### 6.4 Segredos e rede

- Docker secrets: `jwt_secret` e `internal_token`.
- Segredos gerados por `scripts/gerar-segredos.sh` e ignorados pelo Git.
- Apenas 80/443 públicos.
- Portas internas publicadas em `127.0.0.1`.
- `/internal/*` exige `X-Internal-Token` e é bloqueado no nginx.
- `/metrics` não é exposto publicamente.

## 7. Observabilidade

### 7.1 Logs

Formato JSON com:

- `timestamp`, `level`, `service`, `node`, `logger`;
- `request_id`, `method`, `path`, `status`, `latency_ms`;
- eventos de eleição, replicação e falha.

O `X-Request-ID` é gerado no middleware e devolvido ao cliente.

Exemplo:

```json
{"timestamp":"2026-11-14T21:59:40-0300","level":"INFO","service":"match-service","node":"match-3","logger":"match-service","message":"requisicao http","request_id":"a1b2c3","method":"POST","path":"/matches","status":201,"latency_ms":12.4}
```

### 7.2 Métricas

- `jogafacil_http_requests_total`
- `jogafacil_http_request_duration_seconds`
- `jogafacil_state_version`
- `jogafacil_is_leader`
- `jogafacil_leader_changes_total`
- `jogafacil_replication_failures_total`
- `jogafacil_reservation_conflicts_total`
- `jogafacil_circuit_breaker_state`
- `jogafacil_heartbeat_age_seconds`

### 7.3 Prometheus e Grafana

- Prometheus em `127.0.0.1:9090`.
- Grafana em `127.0.0.1:3000`.
- Dashboard provisionado com painéis de:
  - requisições por segundo;
  - erros 5xx;
  - versão do estado por réplica;
  - líder atual;
  - conflitos de reserva;
  - circuit breaker;
  - latência p95;
  - falhas de replicação.

Alarmes:

- serviço fora do ar;
- cluster sem líder;
- replicação atrasada;
- taxa de erro 5xx alta;
- circuit breaker aberto;
- muitos conflitos de reserva.

Validação observada:

```
court-service up
match-1 up
match-2 up
match-3 up
user-service up
```

## 8. Testes automatizados

### 8.1 Unitários

- Persistência: salvar, carregar, backup, corrupção e atomicidade.
- Retry: tentativas, backoff e erros não temporários.
- Circuit breaker: fechado, aberto, meio-aberto e recuperação.
- Prepare/commit/abort e rejeição de termo antigo.
- Idempotência e replay.
- JWT: emissão, validação, expiração e segredo errado.
- Banco: criação, duplicidade, listagem e atualização de papel.
- Regressão das funções da Entrega 3.

Resultado:

```
match-service: 50 passed
court-service: 13 passed
user-service: 17 passed
```

### 8.2 Integração e falhas

- Login, registro, `401` e `403`.
- Escrita com `OWNER` e `ORGANIZER`.
- Concorrência: 1x `201` e 4x `409`.
- Lag e convergência entre réplicas.
- Queda do líder e nova eleição.
- Persistência após restart.
- `court-service` fora do ar e circuit breaker.
- Métricas coletadas pelo Prometheus.

## 9. Roteiro de demonstração

`scripts/demo-entrega4.sh` cobre:

1. Containers e healthchecks.
2. Login, registro, `401` e `403`.
3. HTTPS (quando `BASE` é `https://`).
4. Escrita idempotente.
5. Concorrência.
6. Consistência eventual.
7. Eleição e recuperação do líder.
8. Persistência após restart.
9. `court-service` fora do ar.
10. Métricas e targets do Prometheus.
11. Logs estruturados.

## 10. Evidências sugeridas para o relatório

- Print do `docker compose ps`.
- Print do `/cluster/status` com líder, termo e versão.
- Print da resposta `401` sem token e `403` com papel errado.
- Print do replay idempotente (`201` e `200`).
- Print da concorrência (1x `201`, 4x `409`).
- Print da réplica atrasada e depois convergida.
- Print do líder derrubado e do novo líder.
- Print do estado preservado após restart.
- Print do `court-service` fora do ar com `503`.
- Print do Prometheus com os targets `up`.
- Print do dashboard Grafana.
- Print do `https://SEU_DOMINIO` com o certificado válido.

## 11. Limitações

- Uma única instância EC2; a distribuição é lógica por containers.
- O Bully com termo é uma simplificação didática, não é Raft completo.
- `court-service` e `user-service` não são replicados nesta entrega.
- O TLS externo depende do DuckDNS e da renovação automática.
- O CSP usa `unsafe-inline` por causa do frontend em HTML/JS puro; em produção seria
  melhor usar nonces ou um build separado.
- WAF, KMS e Secrets Manager estão mapeados, mas não são usados no demo.
- Mensageria e broadcast/multicast ficam para a entrega final.

## 12. Próximos passos para a entrega final

- Filas/tópicos para eventos de partida (SQS/SNS ou RabbitMQ).
- Broadcast/multicast de eventos.
- Relatório técnico final com diagramas atualizados.
- Replicação do `user-service` e do `court-service`, se necessário.
- Revisão da política de senhas e rotação de segredos.
- Teste de carga e ajuste de memória na `t3.small`.

## 13. Validação na AWS

Deploy executado em 14/11/2026 na instância `i-04e80b438a1ba9efa`:

| Item | Valor |
| ---- | ----- |
| Tipo | `t3.small` |
| Elastic IP | `35.170.97.213` |
| Volume raiz | 20 GB |
| Frontend HTTP | http://35.170.97.213 |
| Prometheus | `127.0.0.1:9090` (túnel SSH) |
| Grafana | `127.0.0.1:3000` (túnel SSH) |

Validações executadas dentro da instância:

- oito containers saudáveis;
- `match-3` eleito líder;
- login, registro e `/users` funcionando;
- escrita idempotente (`201` e depois `200`);
- concorrência com 1x `201` e 4x `409`;
- réplica pausada e depois convergida;
- líder derrubado, `match-2` assumiu e `match-3` voltou;
- estado preservado após restart;
- `court-service` fora do ar com `503` e circuito aberto na segunda tentativa;
- Prometheus com os cinco alvos `up`;
- logs JSON com `request_id`.

O TLS será ativado assim que o subdomínio DuckDNS estiver apontando para o Elastic IP.
