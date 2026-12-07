# Relatório Técnico Final — JogaFácil

**Disciplina:** Sistemas Distribuídos
**Autores:** Samuel de Mello Cagnani, Ana Carolina Fuentes
**Data:** 07/12/2026
**Repositório:** https://github.com/SamuelCagnani/joga-facil

## 1. Objetivo

O JogaFácil é uma plataforma distribuída para gerenciamento de quadras
esportivas e organização de partidas. O sistema permite que jogadores encontrem
quadras e partidas, reservem horários e ocupem vagas, enquanto donos de
estabelecimentos gerenciam quadras, horários e ocupação. A solução foi
implantada integralmente em serviços gerenciados da AWS.

## 2. Ambiente publicado

| Item | Endereço |
|---|---|
| Plataforma | https://joga-facil.app.br |
| API | https://joga-facil.app.br/api |
| API Gateway direto | https://3bl3gtyqt9.execute-api.us-east-1.amazonaws.com |
| Região | us-east-1 |
| Cluster ECS | jogafacil-dev |
| Tabela DynamoDB | jogafacil-dev-data |

## 3. Arquitetura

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

### Decisões arquiteturais

- **CloudFront + WAF na borda:** HTTPS, cache da SPA, WAF com regras
  gerenciadas e rate limit. O WAF da AWS não suporta stage de HTTP API, então a
  proteção fica na distribuição CloudFront.
- **API Gateway HTTP API + VPC Link + Cloud Map:** expõe os serviços ECS sem
  ALB/NAT, reduzindo custo.
- **ECS Fargate + Service Connect:** execução em containers e descoberta
  interna por nomes lógicos (`user-service`, `court-service`, `match-1..3`).
- **DynamoDB single-table:** persistência, replicação gerenciada e
  `TransactWriteItems` para concorrência.
- **SNS + SQS:** eventos assíncronos e fan-out para notificação e auditoria.
- **SES:** envio real de e-mails.
- **CloudWatch:** logs JSON, dashboard e alarmes.
- **Terraform:** infraestrutura como código, com state no S3.

## 4. Tecnologias

| Requisito | Tecnologia |
|---|---|
| Arquitetura / middleware | CloudFront, API Gateway, VPC Link, Cloud Map |
| Processos / virtualização | Docker, ECS Fargate, Service Connect |
| Comunicação síncrona | REST/HTTPS (FastAPI + React) |
| Comunicação assíncrona | SNS + SQS |
| Coordenação | Eleição Bully + conditional writes |
| Nomeação | Cloud Map, Service Connect, IDs únicos |
| Consistência / replicação | DynamoDB, transações, GSI |
| Tolerância a falhas | healthchecks, circuit breaker, retry, failover |
| Segurança | JWT, bcrypt, WAF, TLS, Secrets Manager, KMS |
| Observabilidade | CloudWatch Logs, métricas, alarmes, dashboard |
| Infraestrutura | Terraform, ECR, GitHub Actions |

## 5. Modelo de dados

Tabela `jogafacil-dev-data`, chaves `PK`/`SK`, GSI1 `gsi1pk`/`gsi1sk`.

| Item | PK | SK | GSI1PK | GSI1SK |
|---|---|---|---|---|
| User | `USER#id` | `PROFILE` | `EMAIL#email` | `USER#id` |
| Establishment | `EST#id` | `PROFILE` | `OWNER#owner_id` | `EST#id` |
| Court | `COURT#id` | `PROFILE` | `EST#est_id` | `COURT#id` |
| Schedule | `COURT#id` | `SCHEDULE` | — | — |
| Slot | `COURT#id` | `SLOT#date#start` | — | — |
| Match | `MATCH#id` | `PROFILE` | `DATE#date` | `START#time#id` |
| Participant | `MATCH#id` | `PLAYER#user_id` | `PLAYER#user_id` | `MATCH#id` |
| Event | `EVENT#id` | `EVENT` | — | — |
| Idempotency | `IDEMP#key` | `IDEMP` | — | — |
| Clock | `CLOCK#service` | `CLOCK` | — | — |

## 6. Requisitos implementados

### 6.1 Arquitetura e middleware
Estilo de microsserviços com quatro serviços independentes. Middleware de
entrada com CloudFront, WAF, API Gateway e VPC Link. Comunicação interna via
Service Connect e Cloud Map.

### 6.2 Processos e virtualização
Serviços empacotados em imagens Docker e executados em ECS Fargate. O
match-service roda em três tarefas independentes, atendendo requisições em
paralelo. O cluster tem eleição de líder e healthchecks.

### 6.3 Comunicação
- **Síncrona:** REST/HTTPS entre frontend, API Gateway e serviços; chamadas
  internas do match-service ao court-service.
- **Assíncrona:** eventos publicados no SNS e consumidos por filas SQS
  (notificações e auditoria).
- **Broadcast/fan-out:** um evento do SNS é entregue em duas filas distintas.

### 6.4 Coordenação
- Eleição Bully entre `match-1`, `match-2` e `match-3`, com termo e heartbeat.
- Exclusão mútua e concorrência garantidas por `TransactWriteItems` e
  condições no DynamoDB.
- Relógio lógico (contador atômico no DynamoDB) incluído nos eventos.

### 6.5 Nomeação
IDs únicos para recursos (`user_`, `est_`, `court_`, `match_`) e nomes lógicos
de serviço via Cloud Map/Service Connect. O endpoint `/naming` documenta o
esquema em execução.

### 6.6 Consistência e replicação
DynamoDB como fonte de verdade, com replicação gerenciada pela AWS. Escritas de
reserva usam transações condicionais; leituras de disponibilidade consultam os
slots gravados. O match-service mantém três réplicas para disponibilidade e
demonstração de failover.

### 6.7 Tolerância a falhas
- healthchecks e restart automático das tarefas ECS;
- deployment circuit breaker;
- retry com backoff e circuit breaker nas chamadas ao court-service;
- eleição de novo líder quando o líder cai;
- persistência em DynamoDB preserva o estado.

### 6.8 Segurança
- HTTPS nas bordas;
- WAF com regras gerenciadas e rate limit;
- JWT HS256 com emissor, público, expiração e `jti`;
- OAuth Google (Authorization Code + PKCE, state, nonce e `email_verified`);
- códigos de verificação/reset por SES com hash, expiração e rate limit;
- `token_version`: troca de papel ou senha invalida tokens antigos;
- bcrypt para senhas;
- papéis `PLAYER`, `ORGANIZER`, `OWNER`, `ADMIN`;
- autorização por dono do estabelecimento;
- Secrets Manager para JWT e token interno;
- KMS no DynamoDB;
- `/internal/*` não exposto no API Gateway.

### 6.9 Observabilidade
Logs JSON no CloudWatch, dashboard com métricas de API, ECS e SQS, e alarmes
para erros 5xx, fila acumulada, CPU e tarefas ausentes.

## 7. Funcionalidades de negócio

- cadastro e login de jogadores e donos;
- login e cadastro com Google (jogador e dono);
- verificação de e-mail no cadastro local e recuperação de senha por código;
- auto-cadastro de dono, com estabelecimento e quadras criados no painel;
- vários estabelecimentos e quadras por dono;
- busca de quadras e estabelecimentos;
- grade semanal por quadra e disponibilidade por data;
- criação de partidas em slots livres;
- entrada e saída de partidas com controle de vagas;
- cancelamento pelo organizador ou pelo dono da quadra;
- criação e cancelamento de partidas pelo dono da quadra;
- bloqueio de exclusão e de alteração de grade que invalide reservas futuras;
- edição de perfil (nome e senha);
- painel do dono com estabelecimentos, quadras, grade e ocupação;
- administração de usuários e papéis;
- notificações por e-mail transacionais com identidade visual.

## 8. Testes e resultados

### 8.1 Testes automatizados

| Serviço | Testes |
|---|---|
| user-service | 58 |
| court-service | 41 |
| match-service | 70 |
| notification-service | 12 |
| **Total backend** | **181** |
| Frontend E2E (Playwright) | 22 |

Todos passando, com `ruff` sem erros e `terraform validate` OK.

### 8.2 Testes E2E no ambiente AWS

Executados contra `https://joga-facil.app.br`, em duas execuções consecutivas:

- jogador: login, busca, disponibilidade, criação, entrada, saída,
  cancelamento, “Minhas partidas” e edição de perfil/senha;
- dono: onboarding com conta nova, primeiro estabelecimento, duas quadras,
  grade e ocupação; criação de estabelecimento/quadra, grade, ocupação,
  criação e cancelamento de partidas, cancelamento de partida de jogador na
  própria quadra, bloqueio de exclusão e de grade com reserva futura;
- admin: filtro de usuários, troca de papel, invalidação do token antigo e
  bloqueio de auto-rebaixamento;
- autorização: rota protegida para anônimo, jogador não cancela partida alheia
  e dono não altera estabelecimento de outro dono;
- OAuth Google: botões no login e nos cadastros (PLAYER/OWNER), callback e
  mensagens de erro;
- e-mail: cadastro pendente + tela de confirmação, login pendente, verificação
  admin, login após verificar e tela de recuperação de senha.

Resultado: **22/22 passando nas duas execuções**.

### 8.3 Teste de concorrência

Testes automatizados cobrem:
- duas tentativas de reserva no mesmo slot: uma vence;
- entrada em partida lotada: retorna 409;
- entrada duplicada: retorna 409;
- saída e cancelamento atualizam contador e slot.

### 8.4 Teste de failover

Procedimento executado no ambiente AWS:
1. líder identificado em `/naming` (match-3);
2. tarefa do líder derrubada via ECS;
3. match-2 assumiu a liderança (termo 3);
4. o match-3 voltou, venceu nova eleição (termo 4) e recuperou o estado;
5. as partidas permaneceram disponíveis durante o processo.

### 8.5 Notificações

O match-service publicou eventos no SNS; o notification-service consumiu a fila
SQS e enviou e-mail via SES com o remetente
`JogaFácil <no-reply@joga-facil.app.br>`. O domínio foi verificado com DKIM e
MAIL FROM e a conta obteve acesso de produção (50.000/dia, 14/s). Os e-mails
transacionais usam HTML responsivo com o wordmark JogaFácil, código em
destaque, botão e fallback em texto. O envio real foi confirmado com
verificação, recuperação de senha e notificações de partida.

### 8.6 Verificação e recuperação por e-mail

O cadastro local cria `email_verified=false` e envia um código de 6 dígitos via
SES. O login fica pendente até a confirmação; contas antigas/seed e OAuth já
são verificadas. Os códigos usam bcrypt, validade de 15 minutos, 5 tentativas e
reenvio com cooldown de 60 segundos. A recuperação de senha usa o mesmo fluxo e
invalida tokens antigos via `token_version`. O admin pode verificar contas
manualmente e criar usuários já verificados. Testes de backend cobrem o código,
expiração, tentativas, cooldown, reset e verificação; o E2E cobre as telas.

## 9. Implantação

- Infraestrutura em Terraform, com state remoto no S3.
- Imagens no ECR e tarefas ECS Fargate.
- Frontend React publicado no S3 e distribuído pelo CloudFront.
- CI no GitHub Actions (testes, lint, build, validação do Terraform).
- Deploy manual no GitHub Actions via OIDC, sem chaves de longa duração.
- OAuth Google com secret no Secrets Manager, environment `Google OAuth` no
  GitHub e redirect URIs no Google Cloud.
- `SES_SENDER` no user-service para verificação e recuperação por e-mail.
- Entrega 4 documentada em `docs/entrega4-ambiente-atual.md`, com roteiro em
  `docs/roteiro-entrega4.md`.

## 10. Custos

A arquitetura evita NAT Gateway e ALB. O custo real observado no Cost Explorer
até 07/12/2026:

| Período | Uso bruto AWS | Créditos | Líquido |
|---|---:|---:|---:|
| Setembro/2026 | US$ 0,35 | −US$ 0,35 | US$ 0,00 |
| Outubro/2026 | US$ 10,33 | −US$ 10,33 | US$ 0,00 |
| Novembro/2026 | US$ 16,29 | −US$ 16,29 | US$ 0,00 |
| Dezembro/2026 (1–7) | US$ 7,73 | −US$ 7,73 | US$ 0,00 |
| **Total** | **US$ 34,70** | **−US$ 34,70** | **US$ 0,00** |

O Billing informa US$ 113,01 de crédito disponível, US$ 26,99 já usado e
aproximadamente **US$ 105,28 restantes** (estimativa no momento da consulta).
O crédito cobre integralmente a conta; a conta líquida está em US$ 0.

O run rate bruto atual é de aproximadamente **US$ 90/mês**, com o ambiente ECS
ligado 24/7:

| Item | US$/mês (aprox.) |
|---|---:|
| ECS Fargate — 6 tarefas 0.25 vCPU / 512 MB | ~54 |
| IPv4 público — 6 tarefas ECS | ~22 |
| WAF | ~8 |
| VPC Link | ~7 |
| Route53 | 0,50 |
| KMS, Secrets, SES, DynamoDB, CloudWatch, etc. | ~3–5 |
| **Total bruto** | **~90–95** |

O EC2 da versão anterior (t3.small/t3.micro) foi encerrado em 06/12/2026; não
há instâncias, volumes, EIPs, NAT Gateway ou ALB ociosos. O forecast de
US$ 19,04 do Cost Explorer ainda é influenciado pela migração e não representa
o run rate atual; o último dia cheio (06/12) foi US$ 3,76 e o recorrente é
~US$ 2,95/dia.

Alertas configurados no AWS Budgets (`infra/terraform/budgets.tf`), com e-mail
para `samuelcagnani@gmail.com`:

- **mensal bruto**: US$ 90/mês, alertas em 50/80/100% actual e 100% forecast;
- **crédito por período**: US$ 105,28 de 07/12 a 16/12, alertas em 50/80/100%
  actual e 100% forecast (80% ≈ US$ 84,22, aviso quando restarem ~US$ 21);
- **crédito esgotado**: US$ 1/mês líquido, alerta em 100% actual quando os
  créditos deixarem de cobrir a conta.

Os budgets são apenas de notificação; não param o ambiente. A data de
expiração de cada crédito deve ser conferida em **Billing → Credits**; o budget
de crédito esgotado cobre o caso de o crédito terminar antes do previsto. O
ambiente será mantido ligado até 15/12/2026, conforme decidido; depois disso a
equipe decide entre `terraform destroy` ou manter reduzido. Google
OAuth/Gmail, GitHub e as ferramentas open source não têm custo; o domínio
`.app.br` custa ~R$ 40/ano no Registro.br e o Route53 US$ 0,50/mês.

## 11. Limitações e trabalhos futuros

- WAF na borda CloudFront, pois o WAF não associa em stage de HTTP API; o
  endpoint direto do API Gateway (`execute-api`) não passa pelo WAF e deve ser
  restringido em produção.
- App Mesh substituído por ECS Service Connect (App Mesh em descontinuação).
- Aurora substituído por DynamoDB por custo e simplicidade.
- Contas de demonstração (incluindo ADMIN) documentadas no README; não devem
  existir em produção.
- As tarefas ECS estão em sub-redes públicas com IP público, embora o security
  group restrinja a entrada; a evolução recomendada é sub-rede privada com VPC
  endpoints.
- Sem HSTS/CSP no CloudFront e sem mTLS no tráfego interno da VPC.
- Prometheus existe no código, mas a coleta oficial é CloudWatch; não há
  tracing distribuído, SLO formal nem alarme específico de DLQ.
- PITR habilitado no DynamoDB; faltam restore drill, backup cross-region e
  alarmes de custo.
- Sem autoscaling, staging, testes de carga ou canary.
- Google OAuth em Testing: apenas os test users cadastrados no Google entram.
- Pagamentos reais, reserva privada, notificações in-app/WhatsApp e LGPD ficam
  para a evolução do produto.
- Evoluções: login sem senha por e-mail, MFA, notificações in-app, testes de
  carga e tracing.

## 12. Conclusão

O JogaFácil atende aos blocos de arquitetura, processos, comunicação,
coordenação, nomeação, consistência/replicação, tolerância a falhas e
segurança. O sistema está publicado, com frontend próprio, fluxo de negócio
completo, notificações, dados persistidos no DynamoDB, três réplicas do
match-service, eleição de líder, eventos assíncronos e monitoramento na AWS.
