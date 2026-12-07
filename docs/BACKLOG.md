# Backlog

## Concluído

- Verificação de e-mail no cadastro local (código de 6 dígitos via SES).
- Recuperação de senha por código de e-mail.
- Invalidação de sessões antigas após reset (`token_version`).
- Verificação manual por ADMIN e criação de usuário já verificado por ADMIN.
- E2E do onboarding com conta pendente + verificação admin + login.
- Domínio próprio no SES (`no-reply@joga-facil.app.br`) com DKIM, MAIL FROM e
  acesso de produção.
- E-mails transacionais com identidade visual JogaFácil (HTML + texto).

Detalhes em `docs/email.md` e `docs/entrega4-ambiente-atual.md`.

## Próximas evoluções

### Segurança e operação

- Restringir o endpoint direto do API Gateway ao CloudFront (o WAF cobre apenas
  o caminho CloudFront).
- HSTS, CSP e demais headers de segurança no CloudFront.
- mTLS ou TLS no tráfego interno entre serviços.
- Rotação de segredos, MFA e login sem senha por e-mail.
- Auditoria de ações administrativas e CloudTrail/GuardDuty/Config.
- Alarme de DLQ, WAF logs e AWS Budgets.

### Confiabilidade e escala

- Autoscaling do ECS, staging e canary/blue-green.
- Tracing distribuído (OpenTelemetry/X-Ray), coleta das métricas Prometheus,
  SLOs e testes de carga.
- Outbox/retry para eventos e idempotência no consumidor de notificações.
- Restore drill do PITR e backup cross-region.
- Paginação e busca server-side para quadras e partidas (hoje há `scan`).

### Produto

- Pagamentos/Pix, assinatura do dono ou comissão, relatórios financeiros.
- Reserva privada/fechada, lista de espera, partidas recorrentes e convites.
- Geolocalização/mapa, filtros por preço/distância/nível, fotos e comodidades.
- Avaliações, favoritos, chat/WhatsApp e notificações in-app/push.
- LGPD: termos, privacidade, consentimento, exclusão/exportação de conta.
- Google OAuth em produção, analytics, suporte e PWA/mobile.
