# Backlog

## Próxima implementação — verificação de e-mail e recuperação de senha

Status: planejado; não implementado.

### Verificação de e-mail no cadastro

- Campo `email_verified` no usuário (default `false` para cadastro local).
- Código de 6 dígitos ou link assinado enviado pelo SES.
- Guardar apenas o hash do código + expiração (ex.: 15 min) no DynamoDB.
- Endpoints:
  - `POST /auth/verify-email` `{email, code}`
  - `POST /auth/resend-verification` `{email}`
- Login de conta não verificada:
  - retornar `403 email_not_verified` e o frontend mostrar a tela de código;
  - limitar o reenvio (rate limit e cooldown).
- Usuários OAuth Google já chegam com `email_verified` do provedor.
- Contas antigas/seed: marcar como verificadas na migração.
- Contas OAuth podem continuar sem senha; a verificação é para o e-mail local.

### Recuperação de senha

- `POST /auth/forgot-password` `{email}`: sempre responder 202 para não revelar
  se o e-mail existe; enviar código se existir.
- `POST /auth/reset-password` `{email, code, password}`.
- Código com hash, TTL e uso único; invalidar tokens antigos com
  `token_version`.
- Rate limit por e-mail/IP no WAF/API Gateway.
- Frontend: link “Esqueci minha senha” no login e página de redefinição.

### Estratégia de testes

O E2E atual usa e-mails fictícios e não consegue ler códigos. Para não enfraquecer
a produção:

- criar usuários de teste por um endpoint administrativo que já os marca como
  verificados; ou
- usar uma caixa de teste controlada e buscar o código por API somente nesse
  ambiente.

Não usar código fixo nem bypass global em produção.

### Depois disso (opcional)

- Login sem senha por código de e-mail (passwordless).
- Notificações in-app (sino) além do e-mail.
- MFA por TOTP.
