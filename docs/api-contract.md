# Contrato de API — JogaFácil (Entrega Final)

Base pública: `https://joga-facil.app.br/api` (o CloudFront remove `/api`).
Autenticação: `Authorization: Bearer <JWT>`.
Erros: `{"detail": "mensagem"}`.
IDs: `user_`, `est_`, `court_`, `match_` + 8 hex.

## user-service

| Método | Rota | Papel | Corpo / Retorno |
|---|---|---|---|
| POST | `/auth/register` | público | `{name,email,password,role?}` → `{requires_verification,email,user}` (role só `PLAYER` ou `OWNER`) |
| POST | `/auth/login` | público | `{email,password}` → `{token,user}` ou `{requires_verification,email}` |
| POST | `/auth/verify-email` | público | `{email,code}` → `{token,token_type,user}` |
| POST | `/auth/resend-verification` | público | `{email}` → 202 |
| POST | `/auth/forgot-password` | público | `{email}` → 202 |
| POST | `/auth/reset-password` | público | `{email,code,password}` → `{token,token_type,user}` |
| GET | `/auth/me` | autenticado | `user` |
| PATCH | `/auth/me` | autenticado | `{name?,password?}` → `{token,token_type,user}` |
| GET | `/auth/oauth/config` | público | `{google: boolean}` |
| GET | `/auth/google/start?role=PLAYER|OWNER` | público | `302` para o Google |
| GET | `/auth/google/callback` | público | `302` para `/oauth/callback` |
| POST | `/auth/oauth/exchange` | público | `{code}` → `{token,token_type,user}` |
| GET | `/users` | ADMIN | `[user]` |
| POST | `/users` | ADMIN | `{name,email,password,role}` → `user` já verificado |
| PATCH | `/users/{id}/role` | ADMIN | `{role}` → `user` |
| PATCH | `/users/{id}/verify` | ADMIN | verifica manualmente → `user` |

`user = {id,name,email,role,email_verified,created_at}`.

O JWT inclui `ver`. Trocar papel ou senha incrementa `token_version` e invalida
tokens antigos (401 `Sessao expirada`).

Usuários OAuth têm `provider=google` e podem existir sem senha; o login por
senha orienta a usar o Google. E-mail local já existente gera
`email_exists` (sem vínculo automático).

Cadastro local cria `email_verified=false` e envia um código de 6 dígitos via
SES. Contas antigas/seed e OAuth são consideradas verificadas. Códigos de
verificação/reset: hash bcrypt, validade 15 min, 5 tentativas e reenvio com
cooldown de 60 s. Reset incrementa `token_version`.

Usuários de demonstração têm IDs fixos: `user_admin`, `user_owner`,
`user_organizer`, `user_player`.

## court-service

`establishment = {id,owner_id,name,address,description,courts_count,created_at}`
`court = {id,establishment_id,establishment_name,owner_id,name,address,sport,price_per_hour,created_at}`
`schedule = {court_id,weekly:{mon..sun:{open,close,slot_minutes}|null}}`

| Método | Rota | Papel |
|---|---|---|
| POST | `/establishments` | OWNER, ADMIN |
| GET | `/establishments` | público |
| GET | `/establishments/mine` | OWNER, ADMIN |
| GET | `/establishments/{id}` | público |
| PATCH | `/establishments/{id}` | dono, ADMIN |
| DELETE | `/establishments/{id}` | dono, ADMIN (409 se houver reserva futura) |
| POST | `/courts` | dono do estabelecimento, ADMIN |
| GET | `/courts?establishment_id=&sport=` | público |
| GET | `/courts/{id}` | público |
| PATCH | `/courts/{id}` | dono, ADMIN |
| DELETE | `/courts/{id}` | dono, ADMIN (409 se houver reserva futura) |
| GET | `/courts/{id}/schedule` | público |
| PUT | `/courts/{id}/schedule` | dono, ADMIN (409 se a grade invalidar reserva futura) |
| GET | `/courts/{id}/availability?date=YYYY-MM-DD` | público |

`availability = {court_id,date,slots:[{start,end,available,match_id}]}`.
A disponibilidade é calculada a partir da grade semanal e dos itens
`COURT#<id>`/`SLOT#<date>#<start>` gravados pelo match-service.

Seed: se a tabela não tiver estabelecimentos, criar dois estabelecimentos do
dono `user_owner` com quadras de society.

## match-service

`match = {id,court_id,court_name,establishment_name,court_owner_id,title,date,start_time,end_time,max_players,price_per_player,participants_count,status,organizer_id,organizer_name,created_at}`
`participant = {user_id,name,email,joined_at}`
`status ∈ {OPEN, FULL, CANCELLED}`

| Método | Rota | Papel |
|---|---|---|
| POST | `/matches` | PLAYER, ORGANIZER, OWNER, ADMIN |
| GET | `/matches?date=&court_id=&open=` | público |
| GET | `/matches/mine` | autenticado |
| GET | `/matches/{id}` | público (retorna `{match,participants}`) |
| POST | `/matches/{id}/join` | autenticado |
| DELETE | `/matches/{id}/participants/me` | autenticado |
| DELETE | `/matches/{id}` | organizador, dono da quadra, ADMIN |
| GET | `/cluster/status` | público (demo de eleição) |
| GET | `/naming` | público (demo de nomeação) |

Regras:
- Criar partida reserva o slot `COURT#<court_id>`/`SLOT#<date>#<start>` com
  `TransactWriteItems` e condição `attribute_not_exists`. Conflito → 409.
- Entrar usa transação: `Put` do participante com `attribute_not_exists` e
  `Update` do contador com `participants_count < max_players`. Lotada → 409.
- Sair remove o participante e decrementa o contador.
- Cancelar marca `CANCELLED` e libera o slot.
- O organizador entra automaticamente na criação.
- Eleição Bully é mantida para a demonstração; as escritas podem ser atendidas
  por qualquer réplica (DynamoDB garante a consistência).

Eventos publicados no SNS (`SNS_TOPIC_ARN`):
`MATCH_CREATED`, `PLAYER_JOINED`, `MATCH_FULL`, `MATCH_CANCELLED`,
`PLAYER_LEFT`.
Payload: `{event_id,type,timestamp,logical_clock,service,data}`.
`data` inclui dados da partida e e-mails quando disponíveis
(`organizer_email`, `player_email`).

## notification-service

- FastAPI com `GET /health`.
- Thread de consumo da fila `SQS_QUEUE_URL`.
- Envia e-mail via SES (`SES_SENDER`) para os e-mails do evento.
- Em caso de sucesso, apaga a mensagem; em erro, deixa para retry.

## DynamoDB

Tabela: `DYNAMODB_TABLE` (default `jogafacil-dev-data`), chaves `PK`/`SK`,
GSI1 `gsi1pk`/`gsi1sk`.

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

## Frontend (React)

- Base `/api`, JWT em `localStorage`.
- Rotas: `/`, `/login`, `/cadastro`, `/cadastro-dono`, `/quadras`,
  `/quadras/:id`, `/partidas`, `/partidas/:id`, `/minhas-partidas`,
  `/perfil`, `/painel`, `/admin`.
- Painel do dono: estabelecimentos, quadras e editor de grade semanal.
- Tema escuro esmeralda, responsivo, cards e feedback de erro.
