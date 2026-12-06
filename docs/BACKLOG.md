# Backlog

## Concluído

- Verificação de e-mail no cadastro local (código de 6 dígitos via SES).
- Recuperação de senha por código de e-mail.
- Invalidação de sessões antigas após reset (`token_version`).
- Verificação manual por ADMIN e criação de usuário já verificado por ADMIN.
- E2E do onboarding com conta pendente + verificação admin + login.

Detalhes em `docs/email.md`.

## Próximas evoluções

- Login sem senha por código de e-mail (passwordless).
- MFA por TOTP.
- Notificações in-app (sino) além do e-mail.
- Exclusão/anonimização de usuários de teste e LGPD.
- Verificação de domínio de e-mail próprio para o SES (já usamos
  `no-reply@joga-facil.app.br` com DKIM/MAIL FROM).
