# Domínio próprio — joga-facil.app.br

Status: hosted zone criada no Route53 e certificado ACM emitido para o apex e
para `www`, aguardando a troca dos nameservers no Registro.br.

## Nameservers do Route53

Configure estes quatro nameservers no painel do Registro.br, substituindo os
atuais (`a.auto.dns.br` e `b.auto.dns.br`):

```
ns-141.awsdns-17.com
ns-1440.awsdns-52.org
ns-1880.awsdns-43.co.uk
ns-852.awsdns-42.net
```

## Depois da troca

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

## SES (opcional)

Para enviar de `no-reply@joga-facil.app.br`, verifique o domínio no SES e
configure os registros DKIM. O envio atual usa um e-mail verificado.
