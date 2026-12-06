# JogaFácil

Plataforma distribuída de gerenciamento de quadras esportivas e organização de
partidas, executada em infraestrutura AWS gerenciada.

**Ambiente publicado**

| Item | URL |
|---|---|
| Plataforma | https://d1yf0z8r1x3o5c.cloudfront.net |
| API | https://d1yf0z8r1x3o5c.cloudfront.net/api |
| API Gateway (direto) | https://3bl3gtyqt9.execute-api.us-east-1.amazonaws.com |

## Funcionalidades

**Jogador**
- cadastro e login;
- busca de estabelecimentos e quadras;
- consulta de grade de horários e disponibilidade por data;
- criação de partidas em horários livres;
- entrada e saída de partidas;
- acompanhamento das próprias partidas;
- notificações por e-mail.

**Dono de estabelecimento**
- cadastro com papel `OWNER`;
- gerenciamento dos próprios estabelecimentos;
- cadastro de quadras;
- grade semanal de funcionamento e duração dos slots;
- acompanhamento de ocupação.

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

## Rodando o frontend localmente

```bash
cd frontend-react
npm install
VITE_API_BASE_URL=https://d1yf0z8r1x3o5c.cloudfront.net/api npm run dev
```

O build de produção usa `/api` (same-origin via CloudFront):

```bash
npm run build
```

## Testes

Backend (122 testes):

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
APP_URL=https://d1yf0z8r1x3o5c.cloudfront.net npm run e2e
```

E2E validado em 05/12/2026: **5/5 fluxos** (landing, login, quadras,
disponibilidade, criação de partida e painel do dono).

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
- `.github/workflows/deploy.yml`: deploy manual (requer secrets AWS).

## Segurança

- HTTPS nas bordas (CloudFront e API Gateway).
- WAF na borda com regras gerenciadas e rate limit por IP.
- JWT HS256 com emissor, público, expiração e `jti`.
- Senhas com bcrypt.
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

- SES em sandbox: só envia para e-mails verificados.
- Sem domínio próprio; usamos o domínio padrão do CloudFront.
- O WAF protege a borda CloudFront. O WAF da AWS não suporta stage de HTTP API.
- App Mesh foi substituído por ECS Service Connect.
- Aurora foi substituído por DynamoDB (decisão de custo e simplicidade).
- Pagamentos reais estão fora de escopo.
- Uma única região (`us-east-1`).

## Documentação

- [docs/api-contract.md](docs/api-contract.md) — contrato da API.
- [RELATORIO-FINAL.md](RELATORIO-FINAL.md) — relatório técnico final.
- [CHECKLIST-FINAL.md](CHECKLIST-FINAL.md) — checklist de requisitos.
- [DEPLOY-AWS.md](DEPLOY-AWS.md) — deploy e operação.
- [entrega2-comunicacao.md](entrega2-comunicacao.md)
- [entrega3-coordenacao-nomeacao-consistencia.md](entrega3-coordenacao-nomeacao-consistencia.md)
- [entrega4-tolerancia-falhas-seguranca.md](entrega4-tolerancia-falhas-seguranca.md)

A versão da Entrega 4 em Docker Compose/EC2 está preservada na tag `entrega4`.
