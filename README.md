# JogaFácil

Plataforma distribuída de gerenciamento de quadras esportivas e organização de
partidas, executada em infraestrutura AWS gerenciada.

**Ambiente publicado**

| Item | URL |
|---|---|
| Plataforma | https://joga-facil.app.br |
| API | https://joga-facil.app.br/api |
| API Gateway (direto) | https://3bl3gtyqt9.execute-api.us-east-1.amazonaws.com |

## Funcionalidades

**Jogador**
- cadastro e login com e-mail/senha ou Google;
- confirmação de e-mail no cadastro e recuperação de senha por código;
- busca de estabelecimentos e quadras;
- consulta de grade de horários e disponibilidade por data;
- criação de partidas em horários livres;
- entrada e saída de partidas;
- cancelamento da própria partida;
- acompanhamento das próprias partidas;
- edição de perfil (nome e senha);
- notificações por e-mail transacionais com identidade visual.

**Dono de estabelecimento**
- cadastro com papel `OWNER` via e-mail/senha ou Google;
- confirmação de e-mail no cadastro e recuperação de senha por código;
- auto-cadastro de dono; o primeiro estabelecimento é criado no painel;
- vários estabelecimentos e quantas quadras precisar por dono;
- gerenciamento dos próprios estabelecimentos;
- cadastro de quadras;
- grade semanal de funcionamento e duração dos slots;
- acompanhamento de ocupação;
- criação e cancelamento de partidas na própria quadra;
- proteção contra exclusão de quadra/estabelecimento ou alteração de grade que
  invalide reservas futuras.

**Administrador**
- listagem de usuários;
- alteração de papéis.

## Arquitetura

```
navegador
   |
   | HTTPS
   v
CloudFront + WAF
   |-- /        -> S3 (React SPA)
   |-- /api/*   -> API Gateway HTTP API -> VPC Link -> Cloud Map
                                      |
                                      v
                         ECS Fargate + Service Connect
            user-service | court-service | match-1/2/3 | notification
                                      |
                    DynamoDB (fonte de verdade, conditional writes)
                    SNS (eventos) -> SQS (notificações/auditoria) -> SES
                    CloudWatch (logs, métricas, alarmes)
                    Secrets Manager + KMS
                    ECR + Terraform + GitHub Actions
```

## Tecnologias

| Requisito | Tecnologia |
|---|---|
| Arquitetura / middleware | CloudFront, API Gateway, VPC Link, Cloud Map |
| Processos / virtualização | Docker, ECS Fargate, Service Connect |
| Comunicação síncrona | REST/HTTPS (FastAPI + React) |
| Comunicação assíncrona | SNS + SQS |
| Coordenação | Eleição Bully entre 3 réplicas + conditional writes |
| Nomeação | Cloud Map, Service Connect, IDs `user_`, `est_`, `court_`, `match_` |
| Consistência / replicação | DynamoDB single-table, transações e GSI |
| Tolerância a falhas | healthchecks, restart, circuit breaker, retry, failover |
| Segurança | JWT, bcrypt, papéis, WAF, TLS, Secrets Manager, KMS |
| Observabilidade | CloudWatch Logs, métricas, alarmes e dashboard |
| Infraestrutura | Terraform, ECR, GitHub Actions |

## Usuários de demonstração

| Papel | E-mail | Senha |
|---|---|---|
| ADMIN | `admin@jogafacil.com` | `admin1234` |
| OWNER | `owner@jogafacil.com` | `owner1234` |
| ORGANIZER | `organizer@jogafacil.com` | `organizer1234` |
| PLAYER | `player@jogafacil.com` | `player1234` |

Os usuários têm IDs fixos (`user_admin`, `user_owner`, `user_organizer`,
`user_player`) para facilitar a demonstração.

> Contas exclusivas de demonstração. Não mantenha essas credenciais em um
> ambiente de produção; rotacione ou remova os seeds antes de abrir o sistema
> ao público.

## Rodando o frontend localmente

```bash
cd frontend-react
npm install
VITE_API_BASE_URL=https://joga-facil.app.br/api npm run dev
```

O build de produção usa `/api` (same-origin via CloudFront):

```bash
npm run build
```

## Testes

Backend (181 testes):

```bash
cd user-service && ../.venv/bin/python -m pytest tests -q
cd court-service && ../.venv/bin/python -m pytest tests -q
cd match-service && ../.venv/bin/python -m pytest tests -q
cd notification-service && ../.venv/bin/python -m pytest tests -q
```

Lint:

```bash
.venv/bin/ruff check user-service court-service match-service notification-service
```

Frontend e E2E:

```bash
cd frontend-react
npm run build
npx playwright install chromium
APP_URL=https://joga-facil.app.br npm run e2e
```

E2E validado em 06/12/2026: **22/22 fluxos** cobrindo jogador (criar,
entrar, sair, cancelar, minhas partidas e perfil), dono (onboarding com
conta nova, confirmação de e-mail, estabelecimento, duas quadras, grade e
ocupação; CRUD; criação e cancelamento de partidas; bloqueios de
integridade), admin (papéis, invalidação de token, verificação de e-mail e
auto-proteção), autorização, recuperação de senha e OAuth Google (botões,
papéis e callback de erro).

## Deploy

```bash
cd infra/terraform
terraform init
terraform plan
terraform apply
```

O estado fica no S3 `jogafacil-terraform-state-473009223019`.

Para publicar imagens e frontend manualmente, veja
[infra/terraform/README.md](infra/terraform/README.md) e
[DEPLOY-AWS.md](DEPLOY-AWS.md).

CI/CD:
- `.github/workflows/ci.yml`: testes, lint, build e validação do Terraform.
- `.github/workflows/deploy.yml`: deploy manual via OIDC (sem secrets de longa duração).

## Segurança

- HTTPS nas bordas (CloudFront e API Gateway).
- WAF na borda com regras gerenciadas e rate limit por IP.
- JWT HS256 com emissor, público, expiração e `jti`.
- OAuth Google (Authorization Code + PKCE, state, nonce e ID token validado).
- Senhas com bcrypt.
- Códigos de verificação/reset por SES com hash, expiração e rate limit.
- Papéis `PLAYER`, `ORGANIZER`, `OWNER` e `ADMIN`.
- Isolamento multi-tenant: dono só altera seus estabelecimentos/quadras.
- Segredos no Secrets Manager.
- DynamoDB criptografado com KMS.
- `/internal/*` não é exposto no API Gateway.

## Tolerância a falhas e coordenação

- 3 réplicas do match-service com eleição Bully.
- ECS reinicia tarefas que falham.
- Healthchecks e deployment circuit breaker.
- Retry com backoff e circuit breaker nas chamadas ao court-service.
- DynamoDB com transações condicionais evita reserva dupla e excesso de vagas.
- Teste de failover: ao derrubar o líder, um seguidor assume e o estado
  permanece disponível.

## Observabilidade

- Logs JSON no CloudWatch Logs.
- Dashboard CloudWatch.
- Alarmes: erros 5xx, fila de notificações, CPU e tarefas em execução.

## Limitações conhecidas

- O WAF protege a borda CloudFront. O WAF da AWS não suporta stage de HTTP API.
- App Mesh foi substituído por ECS Service Connect.
- Aurora foi substituído por DynamoDB (decisão de custo e simplicidade).
- Pagamentos reais estão fora de escopo.
- Uma única região (`us-east-1`).
- Google OAuth em Testing: apenas os test users cadastrados no Google entram.

## Documentação

- [docs/api-contract.md](docs/api-contract.md) — contrato da API.
- [RELATORIO-FINAL.md](RELATORIO-FINAL.md) — relatório técnico final.
- [CHECKLIST-FINAL.md](CHECKLIST-FINAL.md) — checklist de requisitos.
- [DEPLOY-AWS.md](DEPLOY-AWS.md) — deploy e operação.
- [docs/dns.md](docs/dns.md) — domínio, Route53, ACM e www.
- [docs/oauth.md](docs/oauth.md) — OAuth Google, fluxo e configuração.
- [docs/email.md](docs/email.md) — verificação de e-mail e recuperação de senha.
- [docs/entrega4-ambiente-atual.md](docs/entrega4-ambiente-atual.md) — Entrega 4 no ambiente AWS atual.
- [docs/roteiro-entrega4.md](docs/roteiro-entrega4.md) — roteiro didático da apresentação.
- [docs/BACKLOG.md](docs/BACKLOG.md) — próximas evoluções.
