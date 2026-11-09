# JogaFácil — Entrega 3 (Sistemas Distribuídos)

Plataforma distribuída de gerenciamento de quadras esportivas e organização de partidas.

Esta entrega adiciona os mecanismos de **coordenação**, **nomeação** e **consistência**:

- três réplicas do `match-service` com eleição de líder pelo algoritmo **Bully**;
- exclusão mútua nas reservas: todas as escritas passam pelo líder e exigem quórum de maioria;
- replicação primário-backup do estado das partidas;
- modelo de consistência explícito: escrita forte no líder e leitura eventual nos seguidores;
- endpoint de nomeação e endpoint de status do cluster.

## Serviços e portas

| Serviço | Porta externa | Responsabilidade |
| ------- | ------------- | ---------------- |
| frontend (nginx) | 80 | página de demonstração e proxy |
| court-service | 8001 | cadastro e consulta de quadras |
| match-1 | 8002 | réplica 1 do match-service (nó 1) |
| match-2 | 8003 | réplica 2 do match-service (nó 2) |
| match-3 | 8004 | réplica 3 do match-service (nó 3) |

Internamente todas as réplicas do `match-service` escutam na porta 8002 e se encontram pelo
DNS do Docker Compose (`match-1:8002`, `match-2:8002`, `match-3:8002`).

## O que mudou em relação à Entrega 2

- O `match-service` deixou de ser uma instância única e passou a ter três réplicas.
- O lock local (`threading.Lock`) continua existindo, mas agora a coordenação real é feita
  pelo líder eleito, que serializa as escritas entre as réplicas.
- O estado das partidas é replicado para os seguidores com uma versão (contador lógico).
- O nginx ganhou rotas `/replica1/`, `/replica2/` e `/replica3/` para acessar cada réplica.
- O frontend ganhou um painel de coordenação e replicação.

## Estrutura

```
.
├── court-service/
│   ├── app/main.py
│   ├── requirements.txt
│   └── Dockerfile
├── match-service/
│   ├── app/
│   │   ├── main.py       # endpoints públicos e internos
│   │   └── cluster.py    # estado, Bully, heartbeat e replicação
│   ├── tests/test_cluster.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── Dockerfile
├── frontend/
│   ├── index.html
│   └── nginx.conf
├── scripts/demo.sh
├── docker-compose.yml
├── entrega2-comunicacao.md
├── entrega3-coordenacao-nomeacao-consistencia.md
└── DEPLOY-AWS.md
```

## Como rodar

```bash
docker compose up -d --build
docker compose ps
```

Verificar a eleição e o status das réplicas:

```bash
curl localhost/replica1/cluster/status
curl localhost/replica2/cluster/status
curl localhost/replica3/cluster/status
```

Frontend local: http://localhost

Na AWS: http://18.235.0.42

Swagger das réplicas (porta direta): http://localhost:8002/docs,
http://localhost:8003/docs e http://localhost:8004/docs

## Testes automatizados

```bash
cd match-service
pip install -r requirements-dev.txt
python -m pytest tests -q
# 9 passed
```

Os testes cobrem as funções puras do cluster: leitura de peers, maioria, aplicação de versão,
papel do nó, conversão de horário e sobreposição de intervalos.

## Demonstração

O script abaixo executa o roteiro completo: status, escrita, atraso de replicação,
convergência, concorrência e eleição com queda do líder.

```bash
./scripts/demo.sh
```

Passo a passo manual:

1. Status inicial:

```bash
for n in 1 2 3; do curl -s localhost/replica$n/cluster/status; echo; done
```

2. Criar uma partida (a requisição pode cair em qualquer réplica; o seguidor encaminha ao líder):

```bash
CID=$(curl -s localhost/courts | python3 -c 'import sys,json; print(json.load(sys.stdin)[0]["id"])')
curl -s -X POST localhost/matches -H 'Content-Type: application/json' \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada Quinta\",\"date\":\"2026-11-10\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}"
```

3. Pausar a replicação de uma réplica e criar outra partida:

```bash
curl -X POST localhost/replica1/internal/lag \
  -H 'Content-Type: application/json' -d '{"enabled":true}'
curl -s -X POST localhost/matches -H 'Content-Type: application/json' \
  -d "{\"court_id\":\"$CID\",\"title\":\"Pelada Atrasada\",\"date\":\"2026-11-11\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}"
for n in 1 2 3; do curl -s localhost/replica$n/cluster/status; echo; done
```

4. Retomar a replicação e ver a convergência:

```bash
curl -X POST localhost/replica1/internal/lag \
  -H 'Content-Type: application/json' -d '{"enabled":false}'
sleep 3
for n in 1 2 3; do curl -s localhost/replica$n/cluster/status; echo; done
```

5. Derrubar o líder e ver a nova eleição:

```bash
docker compose stop match-3
sleep 5
for n in 1 2; do curl -s localhost/replica$n/cluster/status; echo; done
docker compose start match-3
sleep 7
for n in 1 2 3; do curl -s localhost/replica$n/cluster/status; echo; done
```

6. Teste de concorrência (5 POSTs no mesmo horário):

```bash
for i in 1 2 3 4 5; do
  curl -s -o /tmp/resp_$i -w "POST $i: HTTP %{http_code}\n" \
    -X POST localhost/matches -H 'Content-Type: application/json' \
    -d "{\"court_id\":\"$CID\",\"title\":\"Concorrente $i\",\"date\":\"2026-11-13\",\"start_time\":\"20:00\",\"end_time\":\"21:30\"}" &
done
wait
```

Resultado esperado: uma resposta `201` e quatro respostas `409`.

## Endpoints principais

### Públicos (qualquer réplica)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/health` | status do nó e papel atual |
| POST | `/matches` | cria partida (seguidar encaminha ao líder) |
| GET | `/matches` | lista o estado local |
| DELETE | `/matches/{id}` | remove partida |
| GET | `/cluster/status` | nó, papel, líder, versão e partidas |
| GET | `/naming` | esquema de nomeação e descoberta |

### Internos (entre réplicas)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| POST | `/internal/election` | pedido de eleição |
| POST | `/internal/coordinator` | anúncio do novo líder |
| POST | `/internal/heartbeat` | heartbeat do líder |
| GET | `/internal/state` | estado completo + versão |
| POST | `/internal/replicate` | aplica estado replicado |
| POST | `/internal/lag` | pausa/retoma replicação (demonstração) |

### court-service

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/health` | status do serviço |
| POST | `/courts` | cadastra quadra |
| GET | `/courts` | lista quadras |
| GET | `/courts/{id}` | consulta quadra |
| DELETE | `/courts/{id}` | remove quadra |

## Nomeação

- Serviço lógico: `match-service` e `court-service`.
- Instâncias: `match-1`, `match-2` e `match-3`.
- Recursos: `court_<8 hex>` e `match_<8 hex>`.
- Descoberta: DNS do Docker Compose.
- O líder é identificado pelo nome da instância (por exemplo, `match-3`).

## Modelo de consistência

- **Escrita:** forte/linearizável. O líder serializa e exige maioria (2 de 3) antes de
  responder `201`.
- **Leitura no líder:** sempre atualizada.
- **Leitura em seguidor:** eventual; pode retornar dados atrasados.
- **Versão:** contador lógico crescente, usado para ordenar as atualizações e sincronizar
  réplicas atrasadas.

## Documentação

- [entrega2-comunicacao.md](entrega2-comunicacao.md) — comunicação REST da Entrega 2.
- [entrega3-coordenacao-nomeacao-consistencia.md](entrega3-coordenacao-nomeacao-consistencia.md)
  — detalhes de coordenação, nomeação, replicação e consistência.
- [DEPLOY-AWS.md](DEPLOY-AWS.md) — deploy na AWS EC2.

## Observações

- Os dados ficam em memória e são perdidos quando os containers são reiniciados.
- O ambiente de demonstração usa uma única instância EC2; a distribuição é feita por
  containers. A falha de rede é simulada pelo endpoint `/internal/lag`.
