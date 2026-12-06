# Checklist Final — JogaFácil

Ambiente: https://d1yf0z8r1x3o5c.cloudfront.net
Data da validação: 06/12/2026

## Funcionalidades (MVP)

- [x] Cadastro e autenticação de usuários (`user-service`)
- [x] Perfis PLAYER, ORGANIZER, OWNER, ADMIN
- [x] Cadastro de estabelecimentos (`court-service`)
- [x] Cadastro de quadras
- [x] Cadastro de grade semanal de horários
- [x] Criação de partidas (`match-service`)
- [x] Consulta de partidas com filtros
- [x] Entrada e saída de partidas
- [x] Controle de vagas com transações condicionais
- [x] Reserva de slot sem duplicidade
- [x] Cancelamento de partida
- [x] Notificações por e-mail (`notification-service` + SES)
- [x] Frontend React (jogador, dono e admin)

## Blocos técnicos

- [x] Arquitetura em microsserviços
- [x] Middleware de entrada (CloudFront, API Gateway)
- [x] Containers em ECS Fargate
- [x] Comunicação síncrona REST/HTTPS
- [x] Comunicação assíncrona SNS + SQS
- [x] Fan-out de eventos para duas filas
- [x] Coordenação com eleição Bully
- [x] Exclusão mútua com conditional writes
- [x] Nomeação com Cloud Map, Service Connect e IDs únicos
- [x] Replicação e consistência com DynamoDB
- [x] Relógio lógico nos eventos
- [x] Tolerância a falhas (healthcheck, restart, retry, circuit breaker, failover)
- [x] Segurança (TLS, WAF, JWT, bcrypt, papéis, Secrets Manager, KMS)
- [x] Observabilidade (CloudWatch Logs, dashboard, alarmes)

## Multi-tenant e autorização

- [x] Dono só altera os próprios estabelecimentos/quadras
- [x] Jogador pode criar partida e entrar em partidas
- [x] Organizador/admin podem cancelar partidas
- [x] Admin gerencia papéis

## Segurança

- [x] HTTPS nas bordas
- [x] WAF com regras gerenciadas e rate limit
- [x] JWT com emissor, público, expiração e `jti`
- [x] Senhas com bcrypt
- [x] Segredos no Secrets Manager
- [x] DynamoDB criptografado com KMS
- [x] `/internal/*` não exposto no API Gateway

## Testes

- [x] 122 testes de backend passando
- [x] 5 fluxos E2E Playwright passando na AWS
- [x] `ruff` sem erros
- [x] `terraform validate` OK
- [x] Teste de concorrência (slot e vagas)
- [x] Teste de failover ao vivo
- [x] Pipeline CI no GitHub Actions

## Deploy e operação

- [x] Terraform com state remoto no S3
- [x] Imagens no ECR
- [x] Serviços ECS estáveis
- [x] Frontend no CloudFront
- [x] SES verificado para o remetente
- [x] SNS/SQS operacionais
- [x] Alarmes sem estado ALARM
- [x] Documentação (`README`, `RELATORIO-FINAL`, `DEPLOY-AWS`, `docs/api-contract`)

## Evidências

| Item | Evidência |
|---|---|
| Plataforma | https://d1yf0z8r1x3o5c.cloudfront.net |
| API | https://d1yf0z8r1x3o5c.cloudfront.net/api |
| Cluster | `jogafacil-dev` (6 serviços ECS) |
| Tabela | `jogafacil-dev-data` |
| Fila | `jogafacil-dev-notifications` |
| Tópico | `jogafacil-dev-events` |
| State | `s3://jogafacil-terraform-state-473009223019` |
| E2E | `frontend-react/e2e/jogafacil.spec.ts` |
| CI | `.github/workflows/ci.yml` |
| Deploy | `.github/workflows/deploy.yml` |

## Limitações conhecidas

- SES em sandbox: apenas e-mails verificados recebem notificação.
- Sem domínio próprio (CloudFront padrão).
- WAF na borda CloudFront; HTTP API não aceita associação direta de WAF.
- App Mesh substituído por Service Connect.
- Aurora substituído por DynamoDB.
- Pagamentos reais fora de escopo.
