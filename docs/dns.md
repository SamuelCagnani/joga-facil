# Domínio próprio — joga-facil.app.br

Status: ativo em 06/12/2026. O apex, o `www` e a API respondem pelo CloudFront.

## Validação atual

- `https://joga-facil.app.br` → `200`
- `https://www.joga-facil.app.br` → `301` para o apex
- `https://joga-facil.app.br/api/health/user` → `200`
- Certificado ACM com SANs `joga-facil.app.br` e `www.joga-facil.app.br`

## Nameservers do Route53

Configure estes quatro nameservers no painel do Registro.br, substituindo os
atuais (`a.auto.dns.br` e `b.auto.dns.br`):

```
ns-141.awsdns-17.com
ns-1440.awsdns-52.org
ns-1880.awsdns-43.co.uk
ns-852.awsdns-42.net
```

## Ativação

A propagação pode levar de minutos a algumas horas. Confira:

```bash
dig +short NS joga-facil.app.br
```

Quando aparecerem os nameservers `awsdns`, o certificado ACM valida sozinho.
Então ative o domínio:

```bash
cd infra/terraform
terraform apply -var="enable_custom_domain=true"
```

Isso cria:

- aliases `joga-facil.app.br` e `www.joga-facil.app.br` no CloudFront;
- certificado ACM no CloudFront;
- registros A/AAAA no Route53;
- redirecionamento 301 de `www` para o apex.

## O que muda com o www

- O certificado ACM inclui `www.joga-facil.app.br`.
- O CloudFront aceita os dois nomes.
- `www` responde com `301` para `https://joga-facil.app.br`, evitando duas
  sessões diferentes (o JWT fica no `localStorage` por origem).
- O apex é o endereço canônico da plataforma.

## Validação

```bash
curl -I https://joga-facil.app.br
curl -I https://www.joga-facil.app.br
curl -s https://joga-facil.app.br/api/health/user
```

O primeiro deve retornar `200`, o segundo `301` com `Location` para o apex e o
terceiro o JSON de saúde do user-service.

## SES

O domínio está verificado no SES (DKIM e MAIL FROM) e a conta tem acesso de
produção (50.000/dia, 14/s). O notification-service envia de
`no-reply@joga-facil.app.br`.

```bash
aws ses get-identity-verification-attributes --identities joga-facil.app.br
aws ses get-identity-dkim-attributes --identities joga-facil.app.br
aws ses get-identity-mail-from-domain-attributes --identities joga-facil.app.br
aws sesv2 get-account --query '{ProductionAccessEnabled,Details}'
```
