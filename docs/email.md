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

- Remetente: `no-reply@joga-facil.app.br` (domínio verificado, DKIM/MAIL FROM).
- O user-service recebe `SES_SENDER` no task environment.
- A task role já tem `ses:SendEmail`.
- O notification-service ignora domínios fictícios de demonstração
  (`@jogafacil.com`, `@example.com`) para não gerar bounce.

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
3. Abra o e-mail de `no-reply@joga-facil.app.br` e copie o código.
4. Informe o código na tela de confirmação.
5. Faça logout e use “Esqueci minha senha”.
6. Receba o novo código, redefina a senha e entre.

## Troubleshooting

| Sintoma | Causa provável |
|---|---|
| Não recebeu o e-mail | verifique spam; confira o endereço; use reenviar após 60 s |
| `Código inválido` | código errado ou expirado; reenvie |
| `Muitas tentativas` | 5 tentativas erradas; reenvie o código |
| `Se o e-mail existir...` | forgot sempre responde assim; confira a conta |
| `Use o login com Google` | conta OAuth não tem senha local |
| Conta já existente no cadastro | e-mail já cadastrado; use login/recuperação |
