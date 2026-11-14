# Plano de Execução — Entrega 4

Tolerância a falhas, segurança e observabilidade do JogaFácil.

- **Entrega 3:** concluída em 03/11/2026.
- **Entrega 4:** 07/12/2026.
- **Entrega final:** 14/12/2026.

## 1. Objetivo

Deixar o sistema resiliente, seguro e observável, sem quebrar os mecanismos de
coordenação, nomeação e consistência implementados na Entrega 3.

## 2. Decisões

| Tema | Decisão |
| --- | --- |
| Monitoramento | Prometheus + Grafana |
| Autenticação | `user-service` com SQLite, bcrypt e JWT |
| TLS | DuckDNS + Let's Encrypt (HTTP-01) |
| Instância | `t3.small` |
| Domínio | Subdomínio grátis no DuckDNS |
| Rede | Apenas 80/443 públicos; portas internas em `127.0.0.1` |

## 3. Escopo

### Incluído

- Healthchecks, restart automático e persistência de estado.
- Retry com backoff, circuit breaker e timeouts.
- Replicação com prepare/commit e termo simples.
- Idempotência na criação de partidas.
- Proteção dos endpoints internos.
- TLS externo, autenticação JWT e autorização por papéis.
- Logs estruturados, métricas, dashboard e alarmes.
- Documentação, roteiro de demonstração, deploy e evidências.

### Fora do escopo (entrega final)

- Fila/tópico (SQS/SNS ou RabbitMQ) e broadcast/multicast.
- Relatório técnico final completo.
- WAF, KMS e Secrets Manager em produção.
- Replicação do `court-service` e do `user-service`.
- mTLS interno.

## 4. Diretrizes de código

- Stack madura, sem over-engineering.
- Domínio em português e termos técnicos em inglês.
- Sem comentários e sem docstrings; a lógica fica documentada nos `.md`.
- Arquivos com menos de ~200 linhas e funções com menos de ~40 linhas.
- Classes simples, sem herança: `State`, `Cluster`, `CircuitBreaker`.
- Sem DDD, hexagonal, CQRS, ORM, injeção de dependência ou `async` desnecessário.
- Robustez via validação, testes, tratamento de erro e persistência atômica.

### Stack

| Camada | Escolha |
| --- | --- |
| API | FastAPI + Uvicorn (síncrono) |
| HTTP | requests |
| Auth | PyJWT + bcrypt |
| Banco | sqlite3 da stdlib |
| Estado | JSON com escrita atômica |
| Logs | logging da stdlib |
| Métricas | prometheus_client |
| Testes | pytest + TestClient |
| Lint | ruff |
| Infra | Docker Compose + nginx |
| Monitoramento | Prometheus + Grafana |

## 5. Arquitetura alvo

```
navegador
   |
   | HTTPS 443 (DuckDNS + Let's Encrypt)
   v
nginx (frontend)
   |-- /auth, /users  -> user-service
   |-- /courts        -> court-service
   |-- /matches       -> match-1|2|3
   |-- /cluster       -> match-1|2|3
   |-- /naming        -> match-1|2|3
   |-- /replicaN/     -> match-N

match-1/2/3 (Bully + prepare/commit + persistência)

Prometheus -> /metrics de todos os serviços
Grafana    -> dashboards e alertas
```

## 6. Tolerância a falhas

### 6.1 Compose

- `healthcheck` em todos os serviços.
- `restart: unless-stopped`.
- `depends_on` com `condition: service_healthy` quando necessário.
- Limites de memória para a `t3.small`.
- Volumes:
  - `match-1-data`, `match-2-data`, `match-3-data`
  - `court-data`
  - `user-data`
  - `prometheus-data`, `grafana-data`
  - `certbot-conf`, `certbot-www`

### 6.2 Persistência

- `match-service`: snapshot JSON com `version`, `term`, `matches` e idempotência.
  - Escrita atômica com arquivo temporário + `os.replace`.
  - Backup `.bak`.
  - Carga no startup com validação.
  - Persistir antes de responder `201`.
- `court-service`: snapshot JSON de quadras.
- `user-service`: SQLite com WAL e volume.

### 6.3 Replicação prepare/commit

1. Líder valida conflito.
2. Envia `POST /internal/prepare` com `{term, version, matches}`.
3. Se obtiver maioria, persiste localmente e envia `POST /internal/commit`.
4. Se não obtiver maioria, envia `/internal/abort` e responde `503`.
5. Seguidores guardam estado pendente separado do confirmado.
6. Novo líder descarta pendências antigas e adota somente estado confirmado.
7. `term` é um inteiro persistido e incrementado em cada eleição.
8. Mensagens com `term` menor são rejeitadas.

### 6.4 Idempotência

- Header opcional `Idempotency-Key` em `POST /matches`.
- Se a chave já foi confirmada, retorna a partida existente com `200`.
- Mapa de chaves persistido com limite de entradas.
- Encaminhamento seguidor -> líder propaga a mesma chave.
- `DELETE` permanece idempotente (`204`/`404`).

### 6.5 Resiliência

- Retry com backoff exponencial e jitter.
- Circuit breaker por destino: fechado, aberto e meio-aberto.
- Timeouts explícitos.
- Métricas de retry e estado do breaker.
- Retry somente em operações idempotentes ou com `Idempotency-Key`.

### 6.6 Detecção e recuperação

- `/health/live` e `/health/ready`.
- `/health/ready` retorna `503` sem líder ou sem estado carregado.
- Expor `heartbeat_age`.
- Nginx com `proxy_next_upstream` e timeouts.
- Documentar recuperação de host via CloudWatch/EC2 recovery.

### 6.7 Endpoints internos

- Exigir `X-Internal-Token` em todos os `/internal/*`.
- Comparação com `hmac.compare_digest`.
- Controle de lag em `POST /admin/lag` com JWT `ADMIN`.
- `/metrics` e `/internal/*` não são públicos.

## 7. Segurança

### 7.1 user-service

- `POST /auth/register` (público, cria `PLAYER`).
- `POST /auth/login`.
- `GET /auth/me`.
- `GET /users` (`ADMIN`).
- `PATCH /users/{id}/role` (`ADMIN`).
- Senhas com bcrypt (custo 12), mínimo de 8 caracteres.
- JWT com PyJWT:
  - Claims: `sub`, `email`, `role`, `iat`, `exp`, `jti`, `iss`, `aud`.
  - Expiração de 1 hora.
  - `HS256` com segredo via Docker secret.
- Papéis: `PLAYER`, `ORGANIZER`, `OWNER`, `ADMIN`.
- Seed de usuários de demonstração via variáveis de ambiente.
- Registro público não permite escolher papel.
- Rate limit no nginx para login e registro.

### 7.2 Autorização

- `court-service`:
  - `GET /courts` público.
  - `POST/DELETE /courts` exige `OWNER` ou `ADMIN`.
- `match-service`:
  - `GET /matches` público.
  - `POST/DELETE /matches` exige `ORGANIZER` ou `ADMIN`.
  - Partida guarda `created_by` retirado do JWT.
- Validação local do JWT em cada serviço.
- `401` com `WWW-Authenticate: Bearer`; `403` para papel insuficiente.

### 7.3 TLS

- Bloco 443 e redirect 80 -> 443.
- `/.well-known/acme-challenge/` em HTTP para o certbot.
- Certificados em volume `certbot-conf`.
- TLS 1.2/1.3, HSTS, `server_tokens off`.
- Headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, CSP.
- Bootstrap com certificado dummy e `scripts/init-letsencrypt.sh`.
- Testar em staging antes da emissão real.
- Renovação via timer/cron e reload do nginx.

### 7.4 Segredos e rede

- Docker Compose secrets para `JWT_SECRET` e `INTERNAL_TOKEN`.
- `.env` apenas para configuração não sensível.
- `.gitignore` para `secrets/`, `.env`, certificados e dados.
- Suporte a `/run/secrets/<nome>` com fallback para env.
- Apenas 80/443 públicos; portas internas em `127.0.0.1`.
- Security Group restrito.

## 8. Observabilidade

### 8.1 Logs

- Formatter JSON.
- Campos: `timestamp`, `level`, `service`, `node`, `role`, `request_id`,
  `method`, `path`, `status`, `latency_ms`, `version`.
- Middleware de `X-Request-ID`.
- Eventos de cluster: eleição, novo líder, heartbeat perdido,
  prepare/commit/abort, falha de quórum, carga/salvamento de estado, breaker.
- Nginx com access log em JSON.
- Não logar Authorization, senhas, tokens ou segredos.
- Retenção com `json-file` (`max-size`, `max-file`).

### 8.2 Métricas

- `jogafacil_http_requests_total`
- `jogafacil_http_request_duration_seconds`
- `jogafacil_is_leader`
- `jogafacil_state_version`
- `jogafacil_leader_changes_total`
- `jogafacil_replication_acks`
- `jogafacil_replication_failures_total`
- `jogafacil_reservation_conflicts_total`
- `jogafacil_circuit_breaker_state`
- `jogafacil_heartbeat_age_seconds`
- `jogafacil_auth_failures_total`

### 8.3 Prometheus e Grafana

- Scrape de match-1/2/3, court-service e user-service.
- Alertas:
  - serviço down;
  - nenhum líder por mais de 15s;
  - lag de versão entre réplicas;
  - taxa de erro 5xx alta;
  - falhas de autenticação;
  - circuit breaker aberto.
- Dashboard com throughput, erros, p95, líder por réplica, versão, lag,
  conflitos 409, restarts, CPU/memória e breaker.
- Opcional: node-exporter, cadvisor e Alertmanager.

## 9. Frontend

- Login e registro.
- JWT em `localStorage`.
- `Authorization: Bearer <token>` nas chamadas protegidas.
- Exibir usuário e papel.
- Ações condicionadas ao papel.
- Tratamento de `401` e `403`.
- Manter painel de coordenação/replicação.
- Link para o Grafana.
- Logout.

## 10. Cronograma

### Semana 1 — 17 a 23/11 — Tolerância a falhas

- Seg 17: Elastic IP, DuckDNS, resize, Security Group e branch.
- Ter 18: healthchecks, restart, volumes, limites e persistência do match.
- Qua 19: persistência do court e módulo de resiliência.
- Qui 20: prepare/commit, termo e idempotência.
- Sex 21: token interno, `/admin/lag` e health endpoints.
- Sáb 22: script de falhas e execução local.
- Dom 23: buffer e evidências.

### Semana 2 — 24 a 30/11 — Segurança

- Seg 24: user-service, SQLite, bcrypt, registro e login.
- Ter 25: JWT nos serviços e RBAC.
- Qua 26: frontend de login e RBAC.
- Qui 27: nginx TLS e certbot em staging.
- Sex 28: certificado real, renovação, headers e rate limit.
- Sáb 29: testes ponta a ponta de segurança.
- Dom 30: buffer e documentação parcial.

### Semana 3 — 01 a 07/12 — Observabilidade e fechamento

- Seg 01: logs JSON, request-id e métricas.
- Ter 02: Prometheus, Grafana e dashboard.
- Qua 03: alertas e ajuste de memória.
- Qui 04: roteiro completo e critérios de aceite.
- Sex 05: documentação, README e DEPLOY.
- Sáb 06: deploy AWS e evidências.
- Dom 07: revisão final e entrega.

### Pós-E4 — 08 a 14/12 — Entrega final

- Mensageria e broadcast/multicast.
- Relatório final e diagramas.
- Ensaio da demonstração e defesa oral.

## 11. Mudanças por arquivo

### Novos

- `user-service/Dockerfile`
- `user-service/requirements.txt`
- `user-service/app/main.py`
- `user-service/app/database.py`
- `user-service/app/auth.py`
- `user-service/app/observability.py`
- `user-service/tests/test_auth.py`
- `match-service/app/persistence.py`
- `match-service/app/resilience.py`
- `match-service/app/security.py`
- `match-service/app/observability.py`
- `court-service/app/persistence.py`
- `court-service/app/security.py`
- `court-service/app/observability.py`
- `monitoring/prometheus.yml`
- `monitoring/alerts.yml`
- `monitoring/grafana/provisioning/datasources/datasource.yml`
- `monitoring/grafana/provisioning/dashboards/dashboard.yml`
- `monitoring/grafana/dashboards/jogafacil.json`
- `scripts/demo-entrega4.sh`
- `scripts/init-letsencrypt.sh`
- `scripts/renew-cert.sh`
- `.env.example`
- `entrega4-tolerancia-falhas-seguranca.md`

### Modificados

- `docker-compose.yml`
- `frontend/nginx.conf`
- `frontend/index.html`
- `match-service/app/main.py`
- `match-service/app/cluster.py`
- `court-service/app/main.py`
- `match-service/requirements.txt`
- `court-service/requirements.txt`
- `README.md`
- `DEPLOY-AWS.md`
- `scripts/demo.sh`
- `.gitignore`

## 12. Testes

### Unitários

- Persistência: salvar/carregar, escrita atômica, arquivo corrompido.
- Retry: tentativas, backoff e não repetir 4xx.
- Circuit breaker: fechado -> aberto -> meio-aberto.
- Prepare/commit/abort e descarte de pendências.
- Termo: rejeição de termo antigo.
- Idempotência: replay retorna a mesma partida.
- Auth: hash/verify, JWT válido/expirado/assinatura errada e papéis.
- Regressão das funções da Entrega 3.

### Integração

- Login/registro e RBAC (`401`, `403`).
- Criação de partida com token.
- Queda do líder e nova eleição.
- Persistência após restart.
- `court-service` fora: `503` rápido e recuperação.
- Prepare sem quórum: abort e nenhum estado confirmado.
- Lag e convergência da Entrega 3.
- Concorrência: 1x `201` e 4x `409`.
- HTTPS e redirect.
- `/internal/*` e `/metrics` inacessíveis publicamente.

## 13. Roteiro de demonstração

1. Containers e healthchecks.
2. HTTPS válido e redirect.
3. Registro/login e JWT.
4. `401` sem token e `403` com papel errado.
5. Quadra (`OWNER`) e partida (`ORGANIZER`).
6. Concorrência.
7. Lag e convergência.
8. Queda do líder e nova eleição.
9. Persistência após restart.
10. `court-service` fora e circuit breaker.
11. `/metrics` e Prometheus.
12. Logs JSON com `request_id`.
13. Dashboard e alarmes no Grafana.

## 14. Deploy AWS

1. Elastic IP e associação.
2. Resize para `t3.small`.
3. DuckDNS apontando para o Elastic IP.
4. Security Group: 80/443 públicos; 22 restrito; 8001-8005 locais.
5. Criar `secrets/` e `.env`.
6. `docker compose up -d --build`.
7. Executar `scripts/init-letsencrypt.sh`.
8. Configurar renovação.
9. Rodar `scripts/demo-entrega4.sh`.
10. Coletar evidências e atualizar a documentação.

## 15. Critérios de aceite

- [ ] Container derrubado volta sozinho.
- [ ] Estado sobrevive a restart.
- [ ] Líder cai no meio da escrita; não há estado parcial confirmado.
- [ ] Novo líder assume e converge.
- [ ] `court-service` indisponível gera `503` rápido e recupera.
- [ ] HTTPS válido no DuckDNS; HTTP redireciona.
- [ ] `401` sem token; `403` com papel errado.
- [ ] Registro/login funcionando.
- [ ] `/internal/*`, `/metrics` e portas internas inacessíveis de fora.
- [ ] Logs JSON com `request_id`.
- [ ] Métricas coletadas pelo Prometheus.
- [ ] Dashboard Grafana operacional.
- [ ] Ao menos 3 alarmes configurados.
- [ ] Testes unitários e de integração passando.
- [ ] Regressão da Entrega 3 passando.
- [ ] Documentação completa.
- [ ] Deploy AWS validado.
- [ ] Nenhum segredo commitado.

## 16. Riscos e mitigação

| Risco | Mitigação |
| --- | --- |
| Memória da t3.small | Limites, monitorar `docker stats`, cortar opcionais |
| DuckDNS/DNS | Elastic IP e validar com `dig` antes do certbot |
| Rate limit do Let's Encrypt | Testar em staging |
| Renovação TLS falhar | Timer, alerta e teste manual |
| Quebrar a Entrega 3 | Rodar regressão antes de cada merge |
| Segredos no Git | `.gitignore` e revisão antes de commit |
| Escopo grande | Priorizar critérios de aceite |
| Split brain do Bully | Prepare/commit, termo e quórum; documentar limitação |
| Perda de dados em `down -v` | Documentar e evitar |
| `user-service` ser SPOF | Restart policy; replicação fica para a final |

## 17. Limitações

- Uma única instância EC2; distribuição lógica por containers.
- Bully com termo simplificado, não é Raft completo.
- SQLite no `user-service`, sem replicação.
- `court-service` único, sem replicação.
- TLS externo obrigatório; interno isolado por rede Docker.
- WAF, KMS e Secrets Manager mapeados, mas não usados no demo.
- Mensageria e broadcast ficam para a entrega final.

## 18. Definição de pronto

1. Critérios de aceite marcados.
2. `docker compose up -d --build` sobe tudo saudável.
3. `scripts/demo-entrega4.sh` roda do início ao fim.
4. Testes passando.
5. Deploy AWS validado com HTTPS.
6. Documentação e evidências no repositório.
7. Nenhum segredo ou dado sensível commitado.
8. Regressão da Entrega 3 passando.
