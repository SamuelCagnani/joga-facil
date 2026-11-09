# Deploy na AWS EC2 — Entrega 3

Guia do deploy do JogaFácil em uma instância Amazon EC2. Na Entrega 3 o sistema passa a ter
**cinco containers**: `court-service`, `match-1`, `match-2`, `match-3` e `frontend` (nginx).

## Dados da instância (preenchidos no deploy)

| Item             | Valor                                            |
| ---------------- | ------------------------------------------------ |
| Instance ID      | `i-04e80b438a1ba9efa`                            |
| Nome (tag)       | `jogafacil`                                      |
| Tipo             | `t3.micro` (recomendado `t3.small` para 5 containers) |
| Região           | `us-east-1` (AZ `us-east-1a`)                    |
| AMI              | Ubuntu 24.04 (`ami-0045d7fc2ad003464`)           |
| IP público       | `18.235.0.42`                                    |
| Key pair         | `jogafacil` (chave local `~/.ssh/jogafacil.pem`) |
| Security Group   | `sg-0f7890dcdf1f9388b` (`jogafacil-sg`)          |
| Subnet / VPC     | `subnet-0588f6223891b02e0` / `vpc-019c88cfbb8223edd` |
| Conta AWS        | `473009223019`                                   |

> Atenção: o IP público pode mudar se a instância for parada e iniciada de novo.
> Consulte sempre o IP atual com o comando em "Consultar IP atual".
>
> Memória: com cinco containers, a `t3.micro` (1 GB) pode ficar apertada. Se possível,
> use `t3.small` (2 GB) ou confira o consumo com `docker stats`.

## URLs de acesso

| Serviço | URL |
| ------- | --- |
| Frontend | http://18.235.0.42 |
| court-service | http://18.235.0.42:8001 |
| court-service Swagger | http://18.235.0.42:8001/docs |
| match-1 | http://18.235.0.42:8002 |
| match-2 | http://18.235.0.42:8003 |
| match-3 | http://18.235.0.42:8004 |
| Swagger match-1 | http://18.235.0.42:8002/docs |
| Swagger match-2 | http://18.235.0.42:8003/docs |
| Swagger match-3 | http://18.235.0.42:8004/docs |
| Status das réplicas | http://18.235.0.42/replica1/cluster/status |
| Nomeação | http://18.235.0.42/naming |
| SSH | `ssh -i ~/.ssh/jogafacil.pem ubuntu@18.235.0.42` |

As rotas `/replica1/`, `/replica2/` e `/replica3/` passam pelo nginx na porta 80. Assim, não é
obrigatório abrir as portas 8003 e 8004 no Security Group para a demonstração.

## Passos já executados (deploy)

1. **Instância criada** via AWS CLI na default VPC `us-east-1`, com `user-data` que
   instala Docker, Docker Compose e git:

   ```bash
   aws ec2 run-instances \
     --region us-east-1 \
     --image-id ami-0045d7fc2ad003464 \
     --instance-type t3.micro \
     --key-name jogafacil \
     --security-group-ids sg-0f7890dcdf1f9388b \
     --subnet-id subnet-0588f6223891b02e0 \
     --associate-public-ip-address \
     --user-data file:///tmp/jogafacil-userdata.sh \
     --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=jogafacil}]'
   ```

2. **Código enviado** por `git clone` do repositório público do GitHub na instância:

   ```bash
   ssh -i ~/.ssh/jogafacil.pem ubuntu@18.235.0.42
   git clone https://github.com/SamuelCagnani/joga-facil.git /home/ubuntu/jogafacil
   ```

3. **Containers subidos** com Docker Compose:

   ```bash
   cd /home/ubuntu/jogafacil
   sudo docker compose up -d --build
   ```

4. **Verificação** feita de fora (da máquina local, via IP público):

   ```bash
   # frontend
   curl -I http://18.235.0.42

   # status das três réplicas (líder e versão)
   curl http://18.235.0.42/replica1/cluster/status
   curl http://18.235.0.42/replica2/cluster/status
   curl http://18.235.0.42/replica3/cluster/status

   # nomeação
   curl http://18.235.0.42/naming

   # criar partida (use um id de quadra retornado por /courts)
   curl -X POST http://18.235.0.42/matches -H 'Content-Type: application/json' \
     -d '{"court_id":"<id>","title":"Pelada Quinta","date":"2026-11-10","start_time":"20:00","end_time":"21:30"}'

   # concorrência: 5 POSTs no mesmo horário (esperado 1x201 e 4x409)
   for i in 1 2 3 4 5; do
     curl -s -o /tmp/resp_$i -w "POST $i: HTTP %{http_code}\n" \
       -X POST http://18.235.0.42/matches -H 'Content-Type: application/json' \
       -d '{"court_id":"<id>","title":"Concorrente","date":"2026-11-13","start_time":"20:00","end_time":"21:30"}' &
   done
   wait
   ```

5. **Eleição** (na instância ou via SSH):

   ```bash
   cd /home/ubuntu/jogafacil
   sudo docker compose stop match-3
   sleep 5
   curl http://18.235.0.42/replica1/cluster/status   # novo líder deve ser match-2
   sudo docker compose start match-3
   sleep 7
   curl http://18.235.0.42/replica3/cluster/status   # match-3 volta e sincroniza
   ```

## Comandos úteis (dentro da instância)

```bash
cd /home/ubuntu/jogafacil

sudo docker compose ps                 # ver os 5 containers
sudo docker compose logs -f            # acompanhar logs (eleição, réplica, heartbeat)
sudo docker compose restart            # reiniciar
sudo docker compose down               # derrubar os containers
sudo docker compose up -d --build      # atualizar e subir de novo
```

Atualizar o código a partir do GitHub:

```bash
cd /home/ubuntu/jogafacil
git pull
sudo docker compose up -d --build
```

## Consultar IP atual

```bash
aws ec2 describe-instances --region us-east-1 \
  --instance-ids i-04e80b438a1ba9efa \
  --query 'Reservations[0].Instances[0].{State:State.Name,IP:PublicIpAddress}' --output table
```

## Encerramento (faça após a demonstração)

Os dados são apenas em memória e se perdem de qualquer forma, então o recomendado é
**terminar** a instância para não gerar cobrança.

### Opção A — Terminar (recomendado, para de cobrar)

```bash
aws ec2 terminate-instances --region us-east-1 --instance-ids i-04e80b438a1ba9efa
```

Aguarde o estado `terminated`:

```bash
aws ec2 wait instance-terminated --region us-east-1 --instance-ids i-04e80b438a1ba9efa
```

### Opção B — Parar (mantém a instância, mas o volume EBS continua com custo pequeno)

```bash
aws ec2 stop-instances --region us-east-1 --instance-ids i-04e80b438a1ba9efa
```

> Ao reiniciar (opção B), o IP público pode mudar se não houver Elastic IP. Consulte o
> novo IP com o comando "Consultar IP atual" acima.

### Não esqueça de conferir

```bash
aws ec2 describe-instances --region us-east-1 \
  --filters Name=instance-state-name,Values=running \
  --query 'Reservations[].Instances[].{ID:InstanceId,IP:PublicIpAddress}' --output table
```

Se não aparecer nada, não há instância rodando/cobrando.

## Observações de segurança / rede

- O Security Group `jogafacil-sg` libera: `22` (SSH, restrita ao IP do desenvolvedor — muda com
  frequência, veja a seção "Se o SSH parar de funcionar" abaixo),
  `80`, `8001`, `8002`, `8003` e `8004` (0.0.0.0/0).
- Se quiser reduzir a exposição, mantenha apenas `80` e `8001`; o acesso às réplicas pode ser
  feito por `/replica1/`, `/replica2/` e `/replica3/` através do nginx.
- Os serviços rodam na mesma rede do Docker Compose; as réplicas do `match-service` se encontram
  por `http://match-1:8002`, `http://match-2:8002` e `http://match-3:8002`.
- O endpoint `/internal/lag` é apenas para demonstração da consistência eventual. Em um sistema
  real ele não ficaria exposto publicamente.

### Se o SSH parar de funcionar (Connection timed out)

Normalmente é porque o **seu IP público mudou** e o SG só libera o IP antigo. Confirme:

```bash
curl -s https://api.ipify.org; echo
aws ec2 describe-security-groups --region us-east-1 --group-ids sg-0f7890dcdf1f9388b \
  --query 'SecurityGroups[0].IpPermissions[?FromPort==`22`].IpRanges[].CidrIp' --output json
```

Se o IP não estiver na lista, libere o IP atual e, em seguida, remova a regra antiga:

```bash
NOVO_IP=$(curl -s https://api.ipify.org)

aws ec2 authorize-security-group-ingress --region us-east-1 \
  --group-id sg-0f7890dcdf1f9388b --protocol tcp --port 22 \
  --cidr "$NOVO_IP/32"

# opcional: remover a regra antiga (troque pelo IP que apareceu como desatualizado)
aws ec2 revoke-security-group-ingress --region us-east-1 \
  --group-id sg-0f7890dcdf1f9388b --protocol tcp --port 22 \
  --cidr "IP_ANTIGO/32"
```

Teste novamente:

```bash
ssh -i ~/.ssh/jogafacil.pem ubuntu@18.235.0.42
```

## Deploy da Entrega 3 via scp (executado em 02/11/2026)

Como as mudanças não foram commitadas no Git, o envio foi feito por `scp` de um pacote `.tar.gz`:

```bash
# na máquina local, na raiz do projeto
tar -czf /tmp/jogafacil-entrega3.tar.gz \
  --exclude='./.git' --exclude='./docs/*.pdf' \
  --exclude='__pycache__' --exclude='.pytest_cache' .

scp -i ~/.ssh/jogafacil.pem /tmp/jogafacil-entrega3.tar.gz \
  ubuntu@18.235.0.42:/tmp/jogafacil-entrega3.tar.gz

ssh -i ~/.ssh/jogafacil.pem ubuntu@18.235.0.42
cd /home/ubuntu/jogafacil
tar -xzf /tmp/jogafacil-entrega3.tar.gz
sudo docker compose down --remove-orphans
sudo docker compose up -d --build
sudo docker compose ps
```

Validação pública:

```bash
curl -I http://18.235.0.42
for n in 1 2 3; do curl -s http://18.235.0.42/replica$n/cluster/status; echo; done
curl -s http://18.235.0.42/naming
curl -s http://18.235.0.42:8002/health
curl -s http://18.235.0.42:8003/health
curl -s http://18.235.0.42:8004/health
```

O Security Group foi ajustado para liberar o IP atual na porta 22 e as portas `8003` e `8004`.
