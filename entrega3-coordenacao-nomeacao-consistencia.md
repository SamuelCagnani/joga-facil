# Entrega 3 — Coordenação, Nomeação e Consistência

## 1. Visão geral

A Entrega 3 adiciona ao JogaFácil os mecanismos fundamentais de sistemas distribuídos que
vão além da simples comunicação:

- **coordenação** com eleição de líder (algoritmo Bully) e exclusão mútua nas reservas;
- **nomeação** de serviços, instâncias e recursos;
- **replicação** do estado das partidas entre três réplicas do `match-service`;
- **modelo de consistência** explícito: escrita forte no líder e leitura eventual nos seguidores.

O `court-service` continua sendo um único serviço (porta 8001). O `match-service` agora tem
três réplicas: `match-1` (8002), `match-2` (8003) e `match-3` (8004). Internamente todas usam
a porta 8002 e se encontram pelo DNS do Docker Compose.

## 2. Requisitos atendidos

| Requisito da entrega | Implementação |
| -------------------- | ------------- |
| Mecanismo de coordenação | Eleição Bully entre as três réplicas + escritas serializadas pelo líder |
| Exclusão mútua | Todas as reservas passam pelo líder, que usa lock local e quórum de maioria |
| Esquema de nomeação | Nomes lógicos, DNS do Compose, padrão de IDs e endpoint `/naming` |
| Início da replicação | Primário-backup: líder replica o estado completo + versão para os seguidores |
| Modelo de consistência | Escrita forte/linearizável; leitura eventual nos seguidores |
| Integração com a arquitetura | Tudo dentro do `match-service`, sem criar serviço novo |

## 3. Arquitetura

```
                         navegador
                             |
                          nginx :80
                             |
        +--------------------+--------------------+
        |                    |                    |
    /courts              /matches          /replica1|2|3/
        |                    |                    |
 court-service          upstream             acesso direto
     :8001              match-*              a cada replica
                             |
        +--------------------+--------------------+
        |                    |                    |
     match-1              match-2              match-3
      no 1                 no 2                 no 3
     :8002                :8003                :8004
        \                    |                    /
         +------------ eleicao Bully -------------+
         +------------ replica de estado ----------+
```

- O nginx serve o frontend e faz proxy para `/courts`, `/matches`, `/cluster`, `/naming` e
  para `/replica1/`, `/replica2/`, `/replica3/`.
- As rotas `/replicaN/` permitem consultar uma réplica específica, o que é essencial para
  demonstrar atraso de replicação.
- O `match-service` usa o `court-service` via REST para validar a quadra, como na Entrega 2.

## 4. Nomeação

O esquema de nomes tem três níveis:

| Nível | Nome | Exemplo |
| ----- | ---- | ------- |
| Serviço lógico | `court-service`, `match-service` | `match-service` |
| Instância | `match-1`, `match-2`, `match-3` | `match-2` |
| Recurso | `<tipo>_<8 caracteres hex>`, gerado por UUID | `court_ea1b3a5f`, `match_9c42afb8` |

- A descoberta dos serviços usa o **DNS interno do Docker Compose**: `match-1:8002`,
  `match-2:8002`, `match-3:8002` e `court-service:8001`.
- O líder é identificado pelo nome da instância (`match-2`), não pelo endereço IP.
- O endpoint `GET /naming` devolve o esquema completo em tempo de execução.

Exemplo de resposta do `/naming`:

```json
{
  "cluster": "jogafacil",
  "service": "match-service",
  "instance": {"name": "match-3", "node_id": 3, "address": "http://match-3:8002"},
  "leader": {"name": "match-3", "node_id": 3},
  "services": {
    "court-service": "http://court-service:8001",
    "match-service": [
      "http://match-1:8002",
      "http://match-2:8002",
      "http://match-3:8002"
    ]
  },
  "resource_id_patterns": {
    "court": "court_<8 hex>",
    "match": "match_<8 hex>"
  }
}
```

## 5. Coordenação: eleição de líder (Bully)

Cada réplica recebe um `NODE_ID` (1, 2 ou 3). O algoritmo Bully funciona assim:

1. O nó de **maior ID vivo** é o líder.
2. O líder envia um **heartbeat** para os outros a cada 1 segundo.
3. Se um seguidor passa 3 segundos sem heartbeat, ele inicia uma eleição.
4. Na eleição, o nó envia uma mensagem `ELECTION` para todos os nós com ID maior.
5. Se algum nó maior responder `OK`, o nó que iniciou aguarda a decisão.
6. Se nenhum nó maior responder, ele se declara líder e envia `COORDINATOR` aos menores.

Endpoint interno usado:

| Método | Rota | Função |
| ------ | ---- | ------ |
| POST | `/internal/election` | recebe pedido de eleição |
| POST | `/internal/coordinator` | anuncia o novo líder |
| POST | `/internal/heartbeat` | líder informa que está vivo e qual a versão do estado |

No código (`match-service/app/cluster.py`), o loop de coordenação fica em uma thread em
background. Quando um nó vira líder, ele antes consulta os pares e adota o estado de maior
versão. Isso evita que um líder recém-eleito comece com dados desatualizados.

## 6. Exclusão mútua nas reservas

O recurso compartilhado crítico é o horário de uma quadra. Para evitar duas reservas
simultâneas no mesmo horário:

1. Se a requisição chega em um seguidor, ele **encaminha** para o líder.
2. O líder adquire o lock do estado.
3. Verifica se já existe partida na mesma quadra e data com sobreposição de horário.
4. Se não existe, monta o novo estado e chama a replicação.
5. Só responde `201` depois que a **maioria** (2 de 3) confirma a replicação.
6. Se não houver maioria, responde `503` e não confirma a escrita.

Fluxo de uma escrita:

```
cliente -> nginx -> replica (seguidora)
                        |
                        | encaminha
                        v
                     lider
                        |
                        | lock + valida conflito
                        | grava estado + versao
                        |
              +---------+---------+
              |                   |
          seguidor 1          seguidor 2
              |                   |
              +---------+---------+
                        |
                  maioria (2/3)
                        |
                        v
                    HTTP 201
```

Isso garante que duas requisições concorrentes para o mesmo horário não sejam confirmadas
ao mesmo tempo. O teste com 5 POSTs simultâneos resulta em **1 resposta 201 e 4 respostas 409**.

## 7. Replicação primário-backup

- O líder é a fonte da verdade do estado das partidas.
- Cada escrita gera uma **versão** nova (contador lógico).
- O líder envia o **estado completo** (`matches`) + versão para os seguidores.
- O seguidor só aplica se a versão recebida for **maior** que a local.
- Se o seguidor estiver atrasado, o heartbeat do líder informa a versão mais nova e o seguidor
  busca o estado em `/internal/state`.
- Quando um nó vira líder, ele consulta os pares e adota o estado de maior versão.

Endpoints internos de replicação:

| Método | Rota | Função |
| ------ | ---- | ------ |
| GET | `/internal/state` | devolve estado completo + versão |
| POST | `/internal/replicate` | aplica um estado recebido, se a versão for maior |
| POST | `/internal/lag` | pausa/retoma a replicação (apenas para demonstração) |

A replicação é do estado completo porque o volume de dados da demonstração é pequeno. Em um
sistema maior, o ideal seria replicar um log de operações.

## 8. Modelo de consistência

O modelo adotado é misto:

- **Escrita forte/linearizável:** todas as escritas são serializadas pelo líder e só são
  confirmadas depois do quórum de maioria.
- **Leitura eventual nos seguidores:** um seguidor pode estar atrasado e devolver uma lista
  antiga de partidas. O líder sempre devolve o estado mais atual.
- **Versão como relógio lógico:** cada atualização tem uma versão maior que a anterior. A
  versão permite comparar estados e decidir qual é o mais novo.
- **Convergência:** quando a replicação é retomada, o seguidor busca o estado atualizado no
  próximo heartbeat e converge para a mesma versão do líder.

Trade-off: a escrita forte exige maioria. Se dois nós estiverem indisponíveis, o sistema
recusa escritas (`503`) para não confirmar um dado que não foi replicado. As leituras nos
seguidores continuam disponíveis, mas podem estar desatualizadas.

## 9. Endpoints

### Públicos (qualquer réplica)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/health` | status do nó, serviço e papel atual |
| POST | `/matches` | cria partida; seguidor encaminha ao líder |
| GET | `/matches` | lista o estado local (pode estar atrasado em seguidor) |
| DELETE | `/matches/{id}` | remove partida; seguidor encaminha ao líder |
| GET | `/cluster/status` | nó, papel, líder, versão, partidas e flag de replicação |
| GET | `/naming` | esquema de nomeação e descoberta |

### Internos (entre réplicas)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| POST | `/internal/election` | pedido de eleição |
| POST | `/internal/coordinator` | anúncio do novo líder |
| POST | `/internal/heartbeat` | heartbeat do líder com a versão |
| GET | `/internal/state` | estado completo + versão |
| POST | `/internal/replicate` | aplicação de estado replicado |
| POST | `/internal/lag` | pausa/retoma replicação (demonstração) |

### court-service (sem mudanças)

| Método | Rota | Descrição |
| ------ | ---- | --------- |
| GET | `/health` | status do serviço |
| POST | `/courts` | cadastra quadra |
| GET | `/courts` | lista quadras |
| GET | `/courts/{id}` | consulta quadra |
| DELETE | `/courts/{id}` | remove quadra |

## 10. Como rodar

```bash
docker compose up -d --build
docker compose ps
```

Cinco containers devem estar no ar:

- `court-service` (8001)
- `match-1` (8002)
- `match-2` (8003)
- `match-3` (8004)
- `frontend` / nginx (80)

Acessos:

- Frontend: http://localhost
- Swagger de cada réplica (porta direta): http://localhost:8002/docs,
  http://localhost:8003/docs e http://localhost:8004/docs
- Status: http://localhost/replica1/cluster/status
- Nomeação: http://localhost/naming

Para executar a demonstração automatizada:

```bash
./scripts/demo.sh
```

## 11. Roteiro de demonstração e resultados observados

### 11.1 Status inicial

```bash
curl localhost/replica1/cluster/status
curl localhost/replica2/cluster/status
curl localhost/replica3/cluster/status
```

Resultado observado:

```json
{"node_id":1,"role":"follower","leader_id":3,"leader":"match-3","version":0,...}
{"node_id":2,"role":"follower","leader_id":3,"leader":"match-3","version":0,...}
{"node_id":3,"role":"leader","leader_id":3,"leader":"match-3","version":0,...}
```

O `match-3` venceu a eleição por ter o maior ID.

### 11.2 Escrita e replicação

Criando uma partida:

```bash
curl -X POST localhost/matches -H 'Content-Type: application/json' \
  -d '{"court_id":"court_ea1b3a5f","title":"Pelada Teste","date":"2026-11-10","start_time":"20:00","end_time":"21:30"}'
```

Resultado: `HTTP 201`. As três réplicas passaram a mostrar `version: 1` e `matches_count: 1`.

### 11.3 Consistência eventual

1. Pausar a replicação da réplica 1:

```bash
curl -X POST localhost/replica1/internal/lag \
  -H 'Content-Type: application/json' -d '{"enabled":true}'
```

2. Criar outra partida. Resultado: `HTTP 201` e versão 2 no líder e na réplica 2.
3. A réplica 1 continuou na versão 1 e retornou apenas a primeira partida.
4. Retomar a replicação:

```bash
curl -X POST localhost/replica1/internal/lag \
  -H 'Content-Type: application/json' -d '{"enabled":false}'
```

5. Após alguns segundos, a réplica 1 convergiu para a versão 2 e passou a listar as duas
   partidas.

Isso demonstra a leitura eventual e a convergência.

### 11.4 Eleição com queda do líder

```bash
docker compose stop match-3
```

Após 5 segundos, o `match-2` passou a ser líder e a réplica 1 mostrou `leader_id: 2`.
Uma nova partida foi criada com sucesso pelo novo líder (versão 3).

Depois:

```bash
docker compose start match-3
```

O `match-3` voltou, venceu a eleição (maior ID) e sincronizou o estado de maior versão com os
pares. As três réplicas passaram a mostrar `version: 3` e `matches_count: 3`.

### 11.5 Concorrência

Cinco POSTs simultâneos para o mesmo horário:

```bash
for i in 1 2 3 4 5; do
  curl -s -o /tmp/resp_$i -w "%{http_code}\n" -X POST localhost/matches \
    -H 'Content-Type: application/json' \
    -d '{"court_id":"court_ea1b3a5f","title":"Concorrente","date":"2026-11-13","start_time":"20:00","end_time":"21:30"}' &
done
wait
```

Resultado observado: **1 resposta `201` e 4 respostas `409`**
(`"Ja existe uma reserva nesse horario para esta quadra"`).

## 12. Limitações e próximos passos

- Os dados continuam **em memória** e somem quando o container é reiniciado. O foco desta
  entrega é replicação, não persistência.
- O deploy é feito em uma **única instância EC2**. A distribuição é lógica, por containers.
- A falha de rede é **simulada** com o endpoint `/internal/lag`. Não há partição real de rede.
- O Bully puro não possui termo/época como o Raft. O quórum de maioria impede duas escritas
  confirmadas ao mesmo tempo, mas essa é uma simplificação didática.
- Para a Entrega 4: detecção e recuperação de falhas, criptografia, autenticação/autorização
  e monitoramento.

## 13. Evidências para o relatório

- Print do `docker compose ps` com os cinco containers.
- Print do `/cluster/status` das três réplicas com o líder e as versões.
- Print da réplica atrasada e depois convergida.
- Print da eleição após `docker compose stop match-3`.
- Print do teste de concorrência com 1×201 e 4×409.
- Print do frontend com o painel de coordenação.

## 14. Deploy e validação na AWS

O sistema foi atualizado na instância EC2 da Entrega 2 via `scp` (sem commit/push) e validado
em 02/11/2026.

| Item | Valor |
| ---- | ----- |
| Instância | `i-04e80b438a1ba9efa` (`t3.micro`, `us-east-1`) |
| IP público | `18.235.0.42` |
| Frontend | http://18.235.0.42 |
| Status das réplicas | http://18.235.0.42/replica1/cluster/status |
| Nomeação | http://18.235.0.42/naming |

Validações executadas:

- cinco containers no ar (`court-service`, `match-1`, `match-2`, `match-3`, `frontend`);
- `match-3` eleito líder; `match-1` e `match-2` seguidores;
- escrita via IP público retornou `HTTP 201` e a versão foi replicada nas três réplicas;
- roteiro completo (`scripts/demo.sh`) executado dentro da instância:
  - réplica com replicação pausada ficou atrasada e convergiu;
  - concorrência com 1×`201` e 4×`409`;
  - `match-3` derrubado, `match-2` assumiu e, ao religar, `match-3` voltou como líder e
    sincronizou o estado.

O Security Group `jogafacil-sg` libera `22` (restrita ao IP do desenvolvedor), `80` e
`8001`–`8004`. O endpoint `/internal/lag` é apenas para demonstração.
