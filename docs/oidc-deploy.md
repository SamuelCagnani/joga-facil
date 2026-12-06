# Deploy via OIDC no GitHub Actions

O workflow `.github/workflows/deploy.yml` não usa chaves de longa duração.
Ele assume uma role IAM via OpenID Connect.

## Role

- ARN: `arn:aws:iam::473009223019:role/jogafacil-github-deploy`
- Provider: `arn:aws:iam::473009223019:oidc-provider/token.actions.githubusercontent.com`
- Permissão: `AdministratorAccess` (o Terraform gerencia IAM, KMS, ECS etc.)
- Sessão máxima: 3600 segundos

## Trust policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::473009223019:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": [
            "repo:SamuelCagnani@103051866/joga-facil@1393039273:ref:refs/heads/main",
            "repo:SamuelCagnani@103051866/joga-facil@1393039273:environment:Google*"
          ]
        }
      }
    }
  ]
}
```

O `sub` inclui os IDs do dono e do repositório. O deploy usa o environment
`Google OAuth`, então a trust policy aceita também
`...:environment:Google*` (necessário para acessar as variáveis/secret do
environment). Se o repositório for transferido, renomeado ou o environment for
recriado, atualize esses valores.

## Criação

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com

aws iam create-role \
  --role-name jogafacil-github-deploy \
  --assume-role-policy-document file://trust.json \
  --max-session-duration 3600

aws iam attach-role-policy \
  --role-name jogafacil-github-deploy \
  --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```

## Workflow

O job usa:

```yaml
permissions:
  contents: read
  id-token: write
```

e:

```yaml
- uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: arn:aws:iam::473009223019:role/jogafacil-github-deploy
    role-session-name: jogafacil-deploy
    aws-region: us-east-1
```

## Segurança

- A role só pode ser assumida por tokens emitidos para a branch `main` do
  repositório.
- Não há `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` nos secrets do GitHub.
- Para produção, considere uma role com política restrita e um GitHub
  Environment com aprovação manual.
