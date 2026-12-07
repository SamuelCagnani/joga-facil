# Deploy e operação na AWS

Arquitetura gerenciada do JogaFácil: CloudFront + WAF, API Gateway HTTP API,
ECS Fargate com Service Connect, DynamoDB, SNS/SQS, SES e CloudWatch.

## Pré-requisitos

- Conta AWS com permissão de administrador
- AWS CLI configurado
- Terraform >= 1.6
- Docker
- Node.js 20

## 1. Estado remoto

O Terraform usa o bucket `jogafacil-terraform-state-473009223019` e trava com
`use_lockfile`. O bucket já está criado e versionado.

## 2. Variáveis

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# ajuste os e-mails do SES e o e-mail de alarmes
```

## 3. Aplicar a infraestrutura

```bash
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

## 4. Publicar imagens

```bash
REGISTRY=473009223019.dkr.ecr.us-east-1.amazonaws.com
aws ecr get-login-password --region us-east-1 \
  | docker login --username AWS --password-stdin "$REGISTRY"

for svc in user-service court-service match-service notification-service; do
  docker build -t "$REGISTRY/jogafacil-dev/$svc:latest" "$svc"
  docker push "$REGISTRY/jogafacil-dev/$svc:latest"
done

for svc in user court match-1 match-2 match-3 notification; do
  aws ecs update-service --cluster jogafacil-dev \
    --service "jogafacil-dev-$svc" --force-new-deployment
done
```

## 5. Publicar o frontend

```bash
cd frontend-react
npm ci
npm run build
BUCKET=$(terraform -chdir=../infra/terraform output -raw frontend_bucket)
DIST=$(terraform -chdir=../infra/terraform output -raw cloudfront_distribution_id)
aws s3 sync dist "s3://$BUCKET" --delete
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*"
```

## 6. Validar

```bash
APP=$(terraform -chdir=infra/terraform output -raw custom_domain_url)
curl -s "$APP/api/health/user"
curl -s "$APP/api/health/court"
curl -s "$APP/api/health/match"
curl -s "$APP/api/courts"

cd frontend-react
APP_URL="$APP" npm run e2e
```

## 7. SES

O domínio `joga-facil.app.br` está verificado no SES (DKIM + MAIL FROM) e a
conta tem acesso de produção (50.000/dia, 14/s). O notification-service envia de
`no-reply@joga-facil.app.br`.

```bash
aws ses get-identity-verification-attributes --identities joga-facil.app.br
aws ses get-identity-dkim-attributes --identities joga-facil.app.br
aws ses get-identity-mail-from-domain-attributes --identities joga-facil.app.br
aws sesv2 get-account --query '{ProductionAccessEnabled,Details}'
```

A lista `ses_emails` mantém e-mails verificados usados em testes; com produção
habilitada, qualquer destinatário pode receber.

## 7.1 E-mail de verificação e recuperação

O `user-service` usa o mesmo remetente `no-reply@joga-facil.app.br` para enviar
códigos de 6 dígitos:

- verificação de e-mail no cadastro local;
- recuperação de senha.

A task do user-service recebe `SES_SENDER`; a task role já tem permissão SES.
Códigos: hash bcrypt, validade 15 min, 5 tentativas e reenvio com cooldown de
60 s. Contas antigas/seed e OAuth já são verificadas. Detalhes em
[docs/email.md](docs/email.md).

No E2E do onboarding do dono, configure a variable `E2E_EMAIL` com um e-mail
real (ex.: seu Gmail com alias). O teste não lê o código; ele verifica a conta
pelo admin.

## 8. CI/CD

- `.github/workflows/ci.yml` roda em todo push/PR: testes, lint, build e
  validação do Terraform.
- `.github/workflows/deploy.yml` é manual e usa OIDC, sem chaves de longa
  duração. O workflow assume a role:
  `arn:aws:iam::473009223019:role/jogafacil-github-deploy`.
  A trust policy aceita o repositório `SamuelCagnani/joga-facil` na branch
  `main` e no environment `Google OAuth`. Detalhes em
  [docs/oidc-deploy.md](docs/oidc-deploy.md).
- `.github/workflows/e2e.yml` é manual e roda os 22 fluxos Playwright contra
  a URL informada.

## 8.1 Backfill de dados antigos

Depois do primeiro deploy com as novas regras, rode uma vez:

```bash
python scripts/backfill-owner.py
```

O script preenche `owner_id` nas quadras e `court_owner_id` nas partidas
criadas antes da mudança. Ele é idempotente e pode ser executado novamente sem
efeitos colaterais.

## 8.2 Google OAuth

- Google Cloud: OAuth Client do tipo **Web application**;
- Redirect URIs:
  - `https://joga-facil.app.br/api/auth/google/callback`
  - `http://localhost:8001/auth/google/callback` (opcional)
- Consent screen em **Testing** com os test users.
- GitHub environment `Google OAuth`:
  - variable `GOOGLE_CLIENT_ID`;
  - secret `GOOGLE_CLIENT_SECRET`.
- O deploy passa `TF_VAR_google_client_id`/`TF_VAR_google_client_secret`.
- O Terraform grava `jogafacil-dev/google_oauth` no Secrets Manager e injeta
  no user-service.
- Detalhes do fluxo em [docs/oauth.md](docs/oauth.md).

## 9. Operação

```bash
CLUSTER=jogafacil-dev

aws ecs describe-services --cluster $CLUSTER \
  --services jogafacil-dev-user jogafacil-dev-court \
             jogafacil-dev-match-1 jogafacil-dev-match-2 jogafacil-dev-match-3 \
             jogafacil-dev-notification

aws logs tail /ecs/jogafacil-dev/match-1 --follow
aws logs tail /ecs/jogafacil-dev/notification --follow

aws sqs get-queue-attributes \
  --queue-url https://sqs.us-east-1.amazonaws.com/473009223019/jogafacil-dev-notifications \
  --attribute-names ApproximateNumberOfMessages

aws cloudwatch list-dashboards
aws cloudwatch describe-alarms --state-value ALARM
```

## 10. Custos e alertas de crédito

O custo real observado no Cost Explorer até 07/12/2026 é de **US$ 34,70** de uso
bruto, integralmente coberto por **−US$ 34,70** de créditos (líquido US$ 0). O
Billing mostra aproximadamente **US$ 105,28 restantes** de crédito. O run rate
bruto atual é de ~**US$ 90/mês** com o ambiente ECS ligado 24/7 (Fargate ~54,
IPv4 público ~22, WAF ~8, VPC Link ~7, demais ~4).

Budgets em `infra/terraform/budgets.tf`, com e-mail para
`samuelcagnani@gmail.com`:

| Budget | Limite | Alertas |
|---|---:|---|
| `jogafacil-dev-mensal` (bruto) | US$ 90/mês | 50/80/100% actual + 100% forecast |
| `jogafacil-dev-credito` (período) | US$ 105,28 (07/12–16/12) | 50/80/100% actual + 100% forecast |
| `jogafacil-dev-credito-esgotado` (líquido) | US$ 1/mês | 100% actual |

Os budgets são somente de notificação; não interrompem o ambiente. Verificar:

```bash
aws budgets describe-budgets --account-id 473009223019 \
  --query 'Budgets[].{nome:BudgetName,limite:BudgetLimit.Amount,tipo:TimeUnit}'
```

Confira a data de expiração de cada crédito em **Billing → Credits**; o budget
`jogafacil-dev-credito-esgotado` cobre o caso de o crédito terminar antes do
previsto.

O ambiente fica ligado até **15/12/2026**. Depois disso, decidir entre:

```bash
# encerrar tudo
cd infra/terraform
terraform destroy

# ou manter reduzido: match 3 -> 1 (perde o failover/Bully)
```

O EC2 antigo já foi encerrado; não há instâncias, volumes, EIPs, NAT Gateway
ou ALB ociosos. Google OAuth/Gmail, GitHub e ferramentas open source não têm
custo; o domínio `.app.br` é ~R$ 40/ano e o Route53 US$ 0,50/mês.

## 11. Limitações

- WAF protege a borda CloudFront; o WAF da AWS não associa em stage de HTTP API.
- SES com produção habilitada e domínio verificado.
- Sem pagamentos reais.
- Uma única região.

## 12. Ecossistema

- Frontend: https://joga-facil.app.br
- API: https://joga-facil.app.br/api
- Cluster ECS: `jogafacil-dev`
- Região: `us-east-1`
