# E-mail — verificação de conta e recuperação de senha

Status: ativo em 06/12/2026.

O JogaFácil envia códigos de 6 dígitos via Amazon SES para:

- confirmar o e-mail de contas locais criadas com senha;
- redefinir a senha de qualquer conta local.

Contas OAuth Google e contas antigas/seed são consideradas verificadas e não
recebem código.

## Fluxo de verificação

```
Cadastro local
  -> POST /auth/register {name,email,password,role}
       cria user com email_verified=false
       gera código, salva hash/expiração e envia SES
       retorna 201 {requires_verification:true,email,user} (sem token)

Login de conta pendente
  -> POST /auth/login
       retorna 200 {requires_verification:true,email} (sem token)

Verificação
  -> POST /auth/verify-email {email,code}
       valida código, marca email_verified=true
       retorna {token,token_type,user}

Reenvio
  -> POST /auth/resend-verification {email}
       202 sempre; envia novo código se pendente e fora do cooldown
```

## Fluxo de recuperação

```
POST /auth/forgot-password {email}
  202 sempre (não revela se o e-mail existe)
  envia código se a conta existir e estiver fora do cooldown

POST /auth/reset-password {email,code,password}
  valida código, troca a senha, marca email_verified=true,
  incrementa token_version (invalida sessões antigas)
  retorna {token,token_type,user}
```

## Regras e segurança

| Item | Valor |
|---|---|
| Código | 6 dígitos |
| Armazenamento | hash bcrypt (nunca em texto puro) |
| Validade | 15 minutos |
| Tentativas | 5 por código |
| Reenvio | cooldown de 60 s |
| Forgot/resend | sempre 202 (anti-enumeração) |
| Reset | invalida tokens antigos com `token_version` |
| Contas antigas | `email_verified` ausente = verificada |
| OAuth Google | sempre verificado |

Campos no usuário:

- `email_verified`;
- `verification_code_hash`, `verification_expires_at`,
  `verification_attempts`, `verification_sent_at`;
- `reset_code_hash`, `reset_expires_at`, `reset_attempts`, `reset_sent_at`.

## Endpoints

| Método | Rota | Observação |
|---|---|---|
| POST | `/auth/register` | cria pendente, sem token |
| POST | `/auth/login` | pode retornar `requires_verification` |
| POST | `/auth/verify-email` | código → JWT |
| POST | `/auth/resend-verification` | 202 |
| POST | `/auth/forgot-password` | 202 |
| POST | `/auth/reset-password` | código + nova senha → JWT |
| POST | `/users` | ADMIN cria usuário já verificado |
| PATCH | `/users/{id}/verify` | ADMIN verifica manualmente |

## Envio via SES

- Remetente: `JogaFácil <no-reply@joga-facil.app.br>` (nome de exibição; o
  endereço vem de `SES_SENDER`).
- Domínio verificado, DKIM/MAIL FROM e acesso de produção habilitados.
- O user-service recebe `SES_SENDER` e `FRONTEND_URL` no task environment.
- O notification-service recebe `SES_SENDER`, `SQS_QUEUE_URL` e
  `FRONTEND_URL`.
- As tasks têm `ses:SendEmail`.
- Cada mensagem é enviada com `Body.Text` e `Body.Html` (fallback em texto).
- O notification-service ignora domínios fictícios de demonstração
  (`@jogafacil.com`, `@example.com`) para não gerar bounce.

## Identidade visual dos e-mails

Os e-mails transacionais usam a mesma marca do site:

- wordmark em `frontend-react/public/brand/jogafacil-logo.svg`;
- PNG 3x em `frontend-react/public/brand/jogafacil-email.png`;
- URL pública: `https://joga-facil.app.br/brand/jogafacil-email.png`;
- cabeçalho `#03110e` com a logo, faixa esmeralda `#10b981` e corpo claro;
- título, texto, código de 6 dígitos em destaque, botão esmeralda e rodapé;
- layout em tabelas e CSS inline para Gmail, Outlook e Apple Mail;
- `alt="JogaFácil"` e fallback em texto puro caso as imagens sejam bloqueadas.

Mensagens de conta:

- verificação: “Confirme seu e-mail”, código e botão para
  `/verificar-email?email=...`;
- recuperação: “Redefina sua senha”, código e botão para
  `/redefinir-senha?email=...`.

Mensagens de partida (notification-service):

| Evento | Assunto |
|---|---|
| `MATCH_CREATED` | Sua partida foi criada — JogaFácil |
| `PLAYER_JOINED` | Atualização na partida — JogaFácil |
| `MATCH_FULL` | Partida lotada — JogaFácil |
| `MATCH_CANCELLED` | Partida cancelada — JogaFácil |
| `PLAYER_LEFT` | Atualização na partida — JogaFácil |

Cada e-mail traz um cartão com título, quadra, estabelecimento, data, horário
e o botão “Ver partida” (`FRONTEND_URL/partidas/{id}`). A saudação usa o nome
do organizador ou do jogador; se o token não tiver nome, usa “Olá!”.

## Frontend

- `/verificar-email?email=...`: código, reenviar com cooldown e link para login.
- `/esqueci-senha`: solicita o código.
- `/redefinir-senha?email=...`: código + nova senha + confirmação.
- Login: conta pendente redireciona para a verificação; link “Esqueci minha
  senha”.
- Admin: badge “E-mail pendente” e botão “Verificar e-mail”.

## E2E e `E2E_EMAIL`

Os usuários de teste de admin/autorização/perfil são criados pelo endpoint
admin já verificados, sem envio de e-mail.

No onboarding do dono, o cadastro é feito pela UI e o backend envia um e-mail
real. Para não gerar bounce, o teste usa `E2E_EMAIL` com um endereço real,
normalmente um Gmail com alias:

```
E2E_EMAIL=samuelcagnani@gmail.com
e-mail do teste: samuelcagnani+owner-<sufixo>@gmail.com
```

O Gmail entrega no endereço base, mas cada execução usa um endereço único. O
teste não lê o código: ele usa `PATCH /users/{id}/verify` como admin e depois
faz login. O código real é coberto pelos testes de backend (SES mockado) e pela
demonstração manual.

No GitHub Actions, `E2E_EMAIL` vem da repository variable de mesmo nome; se não
existir, o teste usa o Gmail padrão acima.

## Demonstração manual

1. Abra `https://joga-facil.app.br/cadastro` (ou `/cadastro-dono`).
2. Cadastre uma conta com um e-mail real seu (pode usar `seuemail+codigo@gmail.com`).
3. Abra o e-mail de `JogaFácil` e confira a logo, o código em destaque e o
   botão; copie o código.
4. Informe o código na tela de confirmação.
5. Faça logout e use “Esqueci minha senha”.
6. Receba o novo código, redefina a senha e entre.
7. Para validar a notificação, crie uma partida com um e-mail real e entre
   com outro alias real; confira o e-mail “Atualização na partida” com o
   cartão da partida e o botão “Ver partida”.
8. Se as imagens estiverem bloqueadas no cliente, use “Exibir imagens” ou
   confirme o texto alternativo “JogaFácil”.

## Troubleshooting

| Sintoma | Causa provável |
|---|---|
| Não recebeu o e-mail | verifique spam; confira o endereço; use reenviar após 60 s |
| `Código inválido` | código errado ou expirado; reenvie |
| `Muitas tentativas` | 5 tentativas erradas; reenvie o código |
| `Se o e-mail existir...` | forgot sempre responde assim; confira a conta |
| `Use o login com Google` | conta OAuth não tem senha local |
| Conta já existente no cadastro | e-mail já cadastrado; use login/recuperação |
