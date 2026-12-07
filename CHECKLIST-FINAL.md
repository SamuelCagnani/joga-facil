# Checklist Final — JogaFácil

Ambiente: https://joga-facil.app.br
Data da validação: 07/12/2026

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
- [x] Verificação de e-mail no cadastro local
- [x] Recuperação de senha por código de e-mail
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
- [x] Auto-cadastro de dono com onboarding no painel
- [x] Dono pode ter vários estabelecimentos e quadras
- [x] Jogador pode criar, entrar, sair, cancelar a própria partida e editar o perfil
- [x] Dono pode criar e cancelar partidas na própria quadra
- [x] Organizador/admin/dono podem cancelar partidas conforme permissão
- [x] Admin gerencia papéis e invalida a sessão antiga
- [x] Exclusão de quadra/estabelecimento e alteração de grade bloqueadas com reservas futuras

## Segurança

- [x] HTTPS nas bordas
- [x] WAF com regras gerenciadas e rate limit
- [x] JWT com emissor, público, expiração e `jti`
- [x] OAuth Google (Authorization Code + PKCE, state, nonce e ID token)
- [x] Códigos de verificação/reset com hash, expiração e rate limit
- [x] Senhas com bcrypt
- [x] Segredos no Secrets Manager
- [x] DynamoDB criptografado com KMS
- [x] `/internal/*` não exposto no API Gateway

## Testes

- [x] 181 testes de backend passando
- [x] 22 fluxos E2E Playwright passando na AWS (duas execuções)
- [x] `ruff` sem erros
- [x] `terraform validate` OK
- [x] Teste de concorrência (slot e vagas)
- [x] Teste de failover ao vivo
- [x] Pipeline CI no GitHub Actions
- [x] Workflow manual de E2E

## Deploy e operação

- [x] Terraform com state remoto no S3
- [x] Imagens no ECR
- [x] Serviços ECS estáveis
- [x] Frontend no CloudFront
- [x] SES com domínio verificado (DKIM/MAIL FROM) e acesso de produção
- [x] E-mails transacionais em HTML com wordmark JogaFácil e fallback texto
- [x] Google OAuth com environment `Google OAuth` e secret no Secrets Manager
- [x] `SES_SENDER` no user-service para verificação e recuperação
- [x] SNS/SQS operacionais
- [x] Alarmes sem estado ALARM
- [x] AWS Budgets: mensal bruto US$ 90, crédito US$ 105,28 e crédito esgotado US$ 1
- [x] Crédito AWS cobrindo a conta (US$ 34,70 uso / −US$ 34,70 crédito; líquido US$ 0)
- [ ] Expiração dos créditos conferida em Billing → Credits (pendente)
- [x] Documentação (`README`, `RELATORIO-FINAL`, `DEPLOY-AWS`, `docs/api-contract`, `docs/oauth.md`, `docs/email.md`, `docs/entrega4-ambiente-atual.md`, `docs/roteiro-entrega4.md`, `docs/BACKLOG.md`)

## Evidências

| Item | Evidência |
|---|---|
| Plataforma | https://joga-facil.app.br |
| API | https://joga-facil.app.br/api |
| Cluster | `jogafacil-dev` (6 serviços ECS) |
| Tabela | `jogafacil-dev-data` |
| Fila | `jogafacil-dev-notifications` |
| Tópico | `jogafacil-dev-events` |
| E-mail | `no-reply@joga-facil.app.br` (SES produção) |
| OAuth | Google OAuth (environment `Google OAuth`) |
| State | `s3://jogafacil-terraform-state-473009223019` |
| E2E | `frontend-react/e2e/` (22 testes) |
| CI | `.github/workflows/ci.yml` |
| Deploy | `.github/workflows/deploy.yml` |
| E2E manual | `.github/workflows/e2e.yml` |

## Limitações conhecidas

- WAF na borda CloudFront; HTTP API não aceita associação direta de WAF. O
  endpoint direto do API Gateway não passa pelo WAF.
- App Mesh substituído por Service Connect.
- Aurora substituído por DynamoDB.
- Sem HSTS/CSP no CloudFront e sem mTLS no tráfego interno da VPC.
- Tarefas ECS em sub-redes públicas com IP público; o security group restringe
  a entrada, mas a evolução é sub-rede privada/VPC endpoints.
- Prometheus existe no código, mas a coleta oficial é CloudWatch; sem tracing
  distribuído, SLO formal ou alarme específico de DLQ.
- PITR habilitado; faltam restore drill e backup cross-region; budgets e alerta
  de crédito já configurados.
- Sem autoscaling, staging, testes de carga ou canary.
- Contas de demonstração (incluindo ADMIN) não devem existir em produção.
- Pagamentos reais, reserva privada, notificações in-app/WhatsApp e LGPD ficam
  para a evolução do produto.
- Google OAuth em Testing: apenas os test users cadastrados no Google entram.
- Login sem senha, MFA e notificações in-app estão no backlog.
