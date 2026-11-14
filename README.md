# JogaFácil — Entrega 4

Plataforma distribuída de gerenciamento de quadras esportivas e organização de partidas.

Esta entrega adiciona **tolerância a falhas**, **segurança** e **observabilidade**:

- healthchecks, restart automático e persistência de estado em disco;
- replicação com prepare/commit, termo e idempotência;
- retry com backoff e circuit breaker;
- `user-service` com cadastro, login, JWT e papéis;
- autorização por papel no `court-service` e no `match-service`;
- TLS externo com DuckDNS + Let's Encrypt;
- logs JSON, métricas Prometheus e dashboard Grafana.

## Serviços e portas

| Serviço | Porta externa | Responsabilidade |
| ------- | ------------- | ---------------- |
| frontend (nginx) | 80 / 443 | página de demonstração, TLS e proxy |
| court-service | 8001 (local) | cadastro e consulta de quadras |
| match-1 | 8002 (local) | réplica 1 do match-service (nó 1) |
| match-2 | 8003 (local) | réplica 2 do match-service (nó 2) |
| match-3 | 8004 (local) | réplica 3 do match-service (nó 3) |
| user-service | 8005 (local) | usuários, login, JWT e papéis |
| prometheus | 9090 (local) | coleta de métricas |
| grafana | 3000 (local) | dashboards e alarmes |

As portas marcadas como locais ficam publicadas em `127.0.0.1`. Apenas 80 e 443 são
expostas publicamente. No Docker Compose, os serviços se encontram pelo DNS interno
(`court-service:8001`, `match-1:8002`, `user-service:8005`).

## Arquitetura

```
navegador
   |
   | HTTPS 443 (DuckDNS + Let's Encrypt)
   v
nginx
   |-- /auth, /users  -> user-service
   |-- /courts        -> court-service
   |-- /matches       -> match-1 | match-2 | match-3
   |-- /cluster       -> match-1 | match-2 | match-3
   |-- /naming        -> match-1 | match-2 | match-3
   |-- /replicaN/     -> match-N

match-1/2/3: eleição Bully, prepare/commit, termo e persistência
Prometheus: /metrics de todos os serviços
Grafana: dashboard e alarmes
```

## O que mudou em relação à Entrega 3

- Persistência do estado do `match-service`, do `court-service` e dos usuários.
- Replicação em duas fases (prepare/commit) com termo e idempotência.
- Circuit breaker e retry nas chamadas ao `court-service`.
- Novo `user-service` com SQLite, bcrypt e JWT.
- Escritas de quadras e partidas exigem autenticação e papel adequado.
- TLS no nginx e bloqueio de `/internal/*` na borda.
- Logs JSON, métricas Prometheus e dashboard Grafana.

## Como rodar

```bash
cp .env.example .env
./scripts/gerar-segredos.sh
docker compose up -d --build
docker compose ps
```

O script `gerar-segredos.sh` cria `secrets/jwt_secret.txt` e
`secrets/internal_token.txt`. Esses arquivos são ignorados pelo Git.

Verificar a eleição e o status das réplicas:

```bash
curl localhost/replica1/cluster/status
curl localhost/replica2/cluster/status
curl localhost/replica3/cluster/status
```

Frontend local: http://localhost

## Usuários de demonstração

| Papel | Email | Senha |
| ----- | ----- | ----- |
| ADMIN | `admin@jogafacil.com` | `admin1234` |
| OWNER | `owner@jogafacil.com` | `owner1234` |
| ORGANIZER | `organizer@jogafacil.com` | `organizer1234` |
| PLAYER | `player@jogafacil.com` | `player1234` |

Esses usuários são criados no primeiro start do `user-service`. Em produção, troque as
senhas no `.env` antes do deploy.

## TLS com DuckDNS e Let's Encrypt

Pré-requisitos:

1. Elastic IP associado à instância EC2.
2. Subdomínio DuckDNS apontando para o Elastic IP.
3. Portas 80 e 443 liberadas no Security Group.

Gerar o certificado:

```bash
DOMAIN=jogafacil.duckdns.org EMAIL=seu-email@exemplo.com \
  ./scripts/init-letsencrypt.sh
```

Para testar primeiro no ambiente de staging:

```bash
STAGING=1 DOMAIN=jogafacil.duckdns.org EMAIL=seu-email@exemplo.com \
  ./scripts/init-letsencrypt.sh
```

Depois da emissão real, o script sobe o nginx com o override de TLS:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml ps
```

Renovação:

```bash
./scripts/renew-cert.sh
```

Sugestão de cron na instância:

```cron
0 3 * * * /home/ubuntu/jogafacil/scripts/renew-cert.sh >> /var/log/jogafacil-cert.log 2>&1
```

## Testes automatizados

Cada serviço tem seu próprio pacote `app`; rode os testes separadamente.

```bash
cd match-service
../.venv/bin/python -m pytest tests -q

cd ../court-service
../.venv/bin/python -m pytest tests -q

cd ../user-service
../.venv/bin/python -m pytest tests -q
```

Ou, usando o ambiente padrão:

```bash
cd match-service && python -m pytest tests -q
cd ../court-service && python -m pytest tests -q
cd ../user-service && python -m pytest tests -q
```

Lint:

```bash
.venv/bin/ruff check match-service court-service user-service
```

## Demonstração

Roteiro completo da entrega 3 (coordenação, replicação e consistência):

```bash
./scripts/demo.sh
```

Roteiro da entrega 4 (tolerância a falhas, segurança e observabilidade):

```bash
./scripts/demo-entrega4.sh
```

Os scripts autenticam com os usuários de demonstração, fazem escritas autorizadas,
pausam a replicação, derrubam o líder, reiniciam containers e consultam métricas.

## Endpoints principais

### Públicos

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/health` | status do serviço |
| GET | `/cluster/status` | nó, papel, líder, termo e versão |
| GET | `/naming` | esquema de nomeação e descoberta |
| GET | `/matches` | lista de partidas |
| GET | `/courts` | lista de quadras |

### Autenticação (`user-service`)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| POST | `/auth/register` | cria usuário `PLAYER` |
| POST | `/auth/login` | retorna JWT |
| GET | `/auth/me` | usuário autenticado |
| GET | `/users` | lista usuários (`ADMIN`) |
| PATCH | `/users/{id}/role` | altera papel (`ADMIN`) |

### Escritas protegidas

| Método | Rota | Papéis |
| ------ | ---- | ------ |
| POST | `/courts` | `OWNER`, `ADMIN` |
| DELETE | `/courts/{id}` | `OWNER`, `ADMIN` |
| POST | `/matches` | `ORGANIZER`, `ADMIN` |
| DELETE | `/matches/{id}` | `ORGANIZER`, `ADMIN` |

### Internos (entre réplicas)

Todas as rotas `/internal/*` exigem o header `X-Internal-Token`.

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| POST | `/internal/election` | pedido de eleição |
| POST | `/internal/coordinator` | anúncio do novo líder |
| POST | `/internal/heartbeat` | heartbeat com versão e termo |
| POST | `/internal/prepare` | prepara uma versão nos seguidores |
| POST | `/internal/commit` | confirma a versão preparada |
| POST | `/internal/abort` | descarta a versão preparada |
| GET | `/internal/state` | estado confirmado + termo + versão |
| POST | `/internal/lag` | pausa/retoma replicação (demonstração) |

### Administração

| Método | Rota | Papel |
| ------ | ---- | ----- |
| POST | `/admin/lag` | `ADMIN` |

## Modelo de segurança

- **TLS externo:** nginx com certificado Let's Encrypt, redirect 80 → 443, HSTS e
  headers de segurança.
- **Autenticação:** JWT `HS256` com emissor, público, expiração e `jti`.
- **Senhas:** bcrypt com custo 12 e limite de 72 bytes.
- **Autorização:** papéis `PLAYER`, `ORGANIZER`, `OWNER` e `ADMIN`.
- **Segredos:** Docker secrets para `jwt_secret` e `internal_token`.
- **Rede:** apenas 80/443 públicos; `/internal/*` bloqueado no nginx.
- **Rate limit:** limite de requisições nas rotas de autenticação.

## Tolerância a falhas

- **Healthchecks** e `restart: unless-stopped` em todos os serviços.
- **Persistência atômica** do estado em volumes Docker.
- **Prepare/commit:** o líder só confirma a escrita após a maioria preparar e confirmar.
- **Termo:** cada eleição incrementa o termo; mensagens antigas são rejeitadas.
- **Idempotência:** header `Idempotency-Key` evita duplicação em retries.
- **Retry e circuit breaker:** chamadas ao `court-service` usam backoff e circuito.
- **Failover:** o nginx distribui as requisições e o Bully elege um novo líder.

## Observabilidade

- **Logs:** JSON com serviço, nó, `request_id`, método, rota, status e latência.
- **Métricas:** requisições, erros, latência, versão do estado, líder, conflitos,
  falhas de replicação e circuit breaker.
- **Prometheus:** http://localhost:9090
- **Grafana:** http://localhost:3000 (`admin` / senha do `.env`)
- **Alarmes:** serviço fora do ar, sem líder, replicação atrasada, taxa de erro,
  circuit breaker aberto e conflitos de reserva.

## Observações e limitações

- Os dados ficam em volumes Docker e sobrevivem a restarts dos containers.
- O ambiente de demonstração usa uma única instância EC2; a distribuição é feita por
  containers.
- O certificado Let's Encrypt exige um domínio (DuckDNS) e renovação automática.
- O Bully com termo é uma simplificação didática, não é Raft completo.
- `court-service` e `user-service` não são replicados nesta entrega.
- WAF, KMS e Secrets Manager estão documentados como evolução, mas não são usados no demo.

## Documentação

- [entrega2-comunicacao.md](entrega2-comunicacao.md) — comunicação REST da Entrega 2.
- [entrega3-coordenacao-nomeacao-consistencia.md](entrega3-coordenacao-nomeacao-consistencia.md)
  — coordenação, nomeação, replicação e consistência.
- [entrega4-tolerancia-falhas-seguranca.md](entrega4-tolerancia-falhas-seguranca.md)
  — tolerância a falhas, segurança e observabilidade.
- [DEPLOY-AWS.md](DEPLOY-AWS.md) — deploy na AWS EC2.
- [PLANO-ENTREGA-4.md](PLANO-ENTREGA-4.md) — plano de execução da entrega.
