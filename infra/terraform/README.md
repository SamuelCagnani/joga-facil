# Infraestrutura AWS — JogaFácil

Terraform da plataforma JogaFácil na AWS. Provisiona:

- VPC com 2 subnets públicas (sem NAT), IGW, Security Groups;
- ECR com 4 repositórios;
- ECS Fargate (user, court, match-1/2/3) + Service Connect;
- Cloud Map (SRV) usado pelo API Gateway;
- API Gateway HTTP API + VPC Link;
- CloudFront + WAF (com rota `/api/*` para o API Gateway);
- S3 privado + CloudFront para a SPA;
- DynamoDB single-table com GSI e TTL;
- KMS, Secrets Manager, SNS, SQS, SES, CloudWatch (logs, alarmes, dashboard).

## Pré-requisitos

- Terraform >= 1.6
- AWS CLI autenticado
- Docker (para publicar as imagens)

## Estado remoto

O backend usa o bucket `jogafacil-terraform-state-473009223019`, chave
`jogafacil/dev/terraform.tfstate`, criptografia e lock por arquivo
(`use_lockfile`). O bucket é privado e versionado.

## CI/CD

- `.github/workflows/ci.yml` roda testes, lint, build do frontend e validação
  do Terraform em todo push/PR.
- `.github/workflows/deploy.yml` é manual e usa OIDC, sem secrets de longa
  duração. A role `jogafacil-github-deploy` é assumida pelo workflow.

## Primeira execução

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# edite terraform.tfvars (e-mails do SES, etc.)
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

## Publicar imagens

```bash
AWS_REGION=us-east-1
REGISTRY=$(terraform output -json ecr_repositories | jq -r '."user-service"' | cut -d/ -f1)

aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin "$REGISTRY"

for svc in user-service court-service match-service; do
  docker build -t "$REGISTRY/jogafacil-dev/$svc:latest" "../../$svc"
  docker push "$REGISTRY/jogafacil-dev/$svc:latest"
done
```

Para atualizar um serviço depois de publicar uma nova imagem:

```bash
aws ecs update-service --cluster jogafacil-dev \
  --service jogafacil-dev-user --force-new-deployment
```

## URLs

```bash
terraform output api_url
terraform output cloudfront_url
```

A API pública é consumida pela SPA em `https://<cloudfront>/api/...`.
O CloudFront remove o prefixo `/api` e encaminha ao API Gateway.

## SES (sandbox)

O SES começa em sandbox: verifique o remetente e os destinatários da demo.

```bash
aws ses get-identity-verification-attributes \
  --identities samuelcagnani@gmail.com --region us-east-1
```

## Verificação rápida

```bash
CF=$(terraform output -raw cloudfront_url)
curl -s "$CF/api/health/user"
curl -s "$CF/api/health/court"
curl -s "$CF/api/health/match"
curl -s "$CF/api/naming"
```

## Custos e desligamento

A configuração evita NAT Gateway e ALB para caber no orçamento. Ainda assim,
ECS Fargate, WAF, KMS, Secrets Manager e CloudWatch geram custo enquanto ativos.

Para parar tudo:

```bash
terraform destroy
```

## Observações de arquitetura

- As tarefas ECS rodam em subnets públicas com IP público para baixar imagens,
  mas o Security Group só aceita tráfego do VPC Link e entre tarefas.
- Service Connect resolve os nomes internos (`user-service`, `court-service`,
  `match-1`, `match-2`, `match-3`).
- O API Gateway usa Cloud Map (SRV) para descobrir as tarefas.
- O WAF protege a borda CloudFront, já que o WAF não suporta stage de HTTP API.
- DynamoDB é a fonte de verdade prevista para a próxima fase; por enquanto os
  serviços ainda usam o estado em memória/SQLite da Entrega 4.
