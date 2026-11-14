# Deploy na AWS EC2 — Entrega 4

Guia do deploy do JogaFácil em uma instância Amazon EC2 com Docker Compose, TLS e
monitoramento.

## Dados da instância

| Item | Valor |
| ---- | ----- |
| Instance ID | `i-04e80b438a1ba9efa` |
| Tipo | `t3.small` |
| Região | `us-east-1` (AZ `us-east-1a`) |
| Elastic IP | `35.170.97.213` |
| Security Group | `sg-0f7890dcdf1f9388b` (`jogafacil-sg`) |
| Subnet / VPC | `subnet-0588f6223891b02e0` / `vpc-019c88cfbb8223edd` |
| Conta AWS | `473009223019` |

> O Elastic IP mantém o endereço público mesmo depois de parar e iniciar a instância.
> Sem ele, o DuckDNS e o certificado TLS quebram quando o IP muda.

## URLs

| Serviço | URL |
| ------- | --- |
| Frontend | `https://SEU_DOMINIO` (DuckDNS) |
| Frontend HTTP | `http://SEU_DOMINIO` (redireciona para HTTPS) |
| SSH | `ssh -i ~/.ssh/jogafacil.pem ubuntu@35.170.97.213` |
| Prometheus | `http://localhost:9090` via túnel SSH |
| Grafana | `http://localhost:3000` via túnel SSH |

Túnel para acessar o monitoramento com segurança:

```bash
ssh -i ~/.ssh/jogafacil.pem -L 9090:localhost:9090 -L 3000:localhost:3000 \
  ubuntu@35.170.97.213
```

## Pré-requisitos

1. Elastic IP associado à instância.
2. Subdomínio DuckDNS apontando para o Elastic IP.
3. Security Group com 80/443 públicos, 22 restrito e portas internas fechadas.
4. Docker e Docker Compose instalados (já configurados na instância).

## Security Group

Estado esperado:

- `80` e `443` para `0.0.0.0/0`;
- `22` apenas para o IP do desenvolvedor;
- `8001` a `8005` **não** devem estar públicos.

Conferir:

```bash
aws ec2 describe-security-groups --region us-east-1 \
  --group-ids sg-0f7890dcdf1f9388b \
  --query 'SecurityGroups[0].IpPermissions[].{Proto:IpProtocol,From:FromPort,To:ToPort,Ranges:IpRanges[].CidrIp}' \
  --output json
```

Se o SSH parar de funcionar, o IP do desenvolvedor provavelmente mudou. Libere o IP atual:

```bash
NOVO_IP=$(curl -s https://api.ipify.org)
aws ec2 authorize-security-group-ingress --region us-east-1 \
  --group-id sg-0f7890dcdf1f9388b --protocol tcp --port 22 \
  --cidr "$NOVO_IP/32"
```

Remova a regra antiga depois:

```bash
aws ec2 revoke-security-group-ingress --region us-east-1 \
  --group-id sg-0f7890dcdf1f9388b --protocol tcp --port 22 \
  --cidr "IP_ANTIGO/32"
```

## DuckDNS

1. Acesse https://www.duckdns.org e crie um subdomínio.
2. Aponte o subdomínio para `35.170.97.213`.
3. Valide a resolução:

```bash
dig +short SEU_DOMINIO
```

O resultado deve ser `35.170.97.213`.

## Deploy

```bash
ssh -i ~/.ssh/jogafacil.pem ubuntu@35.170.97.213
cd /home/ubuntu/jogafacil
git pull

cp .env.example .env
# edite .env com o domínio, email e senhas
./scripts/gerar-segredos.sh

docker compose up -d --build
docker compose ps
```

O primeiro start cria os usuários de demonstração no `user-service`.

## TLS

Com o DNS já apontando para o Elastic IP:

```bash
DOMAIN=SEU_DOMINIO EMAIL=seu-email@exemplo.com \
  ./scripts/init-letsencrypt.sh
```

Teste primeiro em staging:

```bash
STAGING=1 DOMAIN=SEU_DOMINIO EMAIL=seu-email@exemplo.com \
  ./scripts/init-letsencrypt.sh
```

Depois da emissão real, o nginx sobe com o override de TLS:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml ps
curl -I https://SEU_DOMINIO
```

Renovação automática:

```bash
./scripts/renew-cert.sh
```

Cron sugerido:

```cron
0 3 * * * /home/ubuntu/jogafacil/scripts/renew-cert.sh >> /var/log/jogafacil-cert.log 2>&1
```

## Validação

```bash
# frontend e TLS
curl -I https://SEU_DOMINIO
curl -I http://SEU_DOMINIO

# status das réplicas
for n in 1 2 3; do
  curl -s https://SEU_DOMINIO/replica$n/cluster/status
  echo
done

# login
curl -s -X POST https://SEU_DOMINIO/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@jogafacil.com","password":"admin1234"}'

# monitoramento local
curl -s localhost:9090/api/v1/targets
curl -s localhost:3000/api/health
```

Roteiro completo:

```bash
./scripts/demo-entrega4.sh
```

## Atualizar o sistema

```bash
cd /home/ubuntu/jogafacil
git pull
docker compose up -d --build
```

Se o TLS já estiver ativo:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build
```

## Comandos úteis

```bash
docker compose ps
docker compose logs -f match-3
docker compose logs -f user-service
docker compose restart match-1
docker compose stop match-3
docker compose start match-3
docker stats
```

## Encerramento

Para parar de cobrar:

```bash
aws ec2 terminate-instances --region us-east-1 \
  --instance-ids i-04e80b438a1ba9efa
```

Se usar apenas `stop`, o Elastic IP continua reservado e o volume EBS continua
gerando custo pequeno.

## Observações de segurança

- Apenas 80/443 são públicos.
- `/internal/*` é bloqueado no nginx e exige `X-Internal-Token`.
- `/metrics` não é exposto pelo nginx; o Prometheus coleta pela rede interna.
- Grafana e Prometheus ficam em `127.0.0.1` e são acessados por túnel SSH.
- Segredos ficam em `secrets/` (ignorado pelo Git) e são montados como Docker secrets.
- O certificado é renovado pelo `scripts/renew-cert.sh`.

## Deploy da Entrega 4 (executado em 14/11/2026)

- Elastic IP `35.170.97.213` associado à instância.
- Instância redimensionada para `t3.small`.
- Volume raiz expandido de 8 GB para 20 GB para comportar as imagens de monitoramento.
- Código enviado por `tar` + `scp`, segredos gerados na instância e
  `docker compose up -d --build` executado com sucesso.
- Validação pública em `http://35.170.97.213`:
  - login e `/users` funcionando;
  - réplicas saudáveis e líder `match-3`;
  - `scripts/demo-entrega4.sh` executado dentro da instância com sucesso;
  - Prometheus com os cinco alvos `up`;
  - Grafana operacional.
- TLS pendente: criar o subdomínio DuckDNS apontando para `35.170.97.213` e executar
  `DOMAIN=... EMAIL=... ./scripts/init-letsencrypt.sh`.
