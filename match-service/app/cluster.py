import logging
import os
import threading
import time

import requests

from app.observability import LEADER_CHANGES, REPLICATION_FAILURES

HEARTBEAT_INTERVAL = float(os.getenv("HEARTBEAT_INTERVAL", "1"))
HEARTBEAT_TIMEOUT = float(os.getenv("HEARTBEAT_TIMEOUT", "3"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "1.0"))


def parse_peers(raw: str) -> dict:
    peers = {}
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        node_id, address = item.split("@", 1)
        address = address.strip().rstrip("/")
        if not address.startswith("http://") and not address.startswith("https://"):
            address = "http://" + address
        peers[int(node_id)] = address
    return peers


def majority(total: int) -> int:
    return total // 2 + 1


def should_apply(current_version: int, incoming_version: int) -> bool:
    return incoming_version > current_version


def termo_aceito(termo_atual: int, termo_recebido: int) -> bool:
    return termo_recebido >= termo_atual


def role(node_id: int, leader_id):
    if leader_id is None:
        return "candidate"
    return "leader" if leader_id == node_id else "follower"


def to_minutes(hhmm: str) -> int:
    horas, minutos = hhmm.split(":")
    return int(horas) * 60 + int(minutos)


def overlaps(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    return start_a < end_b and start_b < end_a


class State:
    def __init__(self):
        self.matches = {}
        self.version = 0
        self.next_version = 0
        self.term = 0
        self.idempotency = {}
        self.lock = threading.Lock()
        self.replication_paused = False

    def apply(self, version: int, matches: dict) -> bool:
        if not should_apply(self.version, version):
            return False
        self.matches = dict(matches)
        self.version = version
        self.next_version = max(self.next_version, version)
        return True


class Cluster:
    def __init__(
        self,
        node_id: int,
        peers: dict,
        state: State,
        salvar_estado=None,
        internal_token=None,
    ):
        self.node_id = node_id
        self.peers = peers
        self.state = state
        self.leader_id = None
        self.last_heartbeat = 0.0
        self.pending = None
        self.salvar_estado = salvar_estado or (lambda: None)
        self.internal_token = internal_token or ""
        self._election_running = False
        self._election_lock = threading.Lock()
        self._started = False

    def log(self, mensagem: str):
        logging.getLogger("match-service").info(
            mensagem,
            extra={"node": f"match-{self.node_id}"},
        )

    def _headers(self):
        if not self.internal_token:
            return {}
        return {"X-Internal-Token": self.internal_token}

    @property
    def other_peers(self):
        return {
            peer_id: url
            for peer_id, url in self.peers.items()
            if peer_id != self.node_id
        }

    def role(self):
        return role(self.node_id, self.leader_id)

    def is_leader(self) -> bool:
        return self.leader_id == self.node_id

    def start(self):
        if self._started:
            return
        self._started = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        time.sleep(2)
        while True:
            try:
                if self.is_leader():
                    self._send_heartbeat()
                else:
                    sem_lider = self.leader_id is None
                    expirou = (
                        self.leader_id is not None
                        and time.time() - self.last_heartbeat > HEARTBEAT_TIMEOUT
                    )
                    if sem_lider or expirou:
                        self.start_election()
            except Exception as erro:
                self.log(f"erro no loop de coordenacao: {erro}")
            time.sleep(HEARTBEAT_INTERVAL)

    def start_election(self):
        with self._election_lock:
            if self._election_running or self.is_leader():
                return
            self._election_running = True

        try:
            self.log("iniciando eleicao")
            self.leader_id = None
            respondeu_ok = False

            for peer_id, url in sorted(self.other_peers.items()):
                if peer_id <= self.node_id:
                    continue
                try:
                    resposta = requests.post(
                        f"{url}/internal/election",
                        json={"node_id": self.node_id},
                        headers=self._headers(),
                        timeout=REQUEST_TIMEOUT,
                    )
                    if resposta.status_code == 200:
                        respondeu_ok = True
                except requests.RequestException:
                    pass

            if not respondeu_ok:
                self.become_leader()
        finally:
            with self._election_lock:
                self._election_running = False

    def become_leader(self):
        estado = self._pull_latest_state()

        with self.state.lock:
            if estado is not None:
                self.state.apply(estado["version"], estado["matches"])
                self.state.term = max(
                    self.state.term, estado.get("term", 0)
                )
            self.state.term += 1
            self.state.next_version = max(
                self.state.next_version, self.state.version
            )
            self.pending = None
            self.salvar_estado()

        self.leader_id = self.node_id
        self.last_heartbeat = time.time()
        LEADER_CHANGES.labels(
            "match-service", f"match-{self.node_id}"
        ).inc()
        self.log(
            f"sou o novo lider (termo {self.state.term}, "
            f"versao {self.state.version})"
        )
        self._announce_leader()

    def _announce_leader(self):
        for peer_id, url in self.other_peers.items():
            try:
                requests.post(
                    f"{url}/internal/coordinator",
                    json={
                        "leader_id": self.node_id,
                        "version": self.state.version,
                        "term": self.state.term,
                    },
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
            except requests.RequestException:
                pass

    def _pull_latest_state(self):
        melhor = None
        for peer_id, url in self.other_peers.items():
            try:
                resposta = requests.get(
                    f"{url}/internal/state",
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
                if resposta.status_code != 200:
                    continue
                estado = resposta.json()
                chave = (estado["version"], estado.get("term", 0))
                if melhor is None:
                    melhor = estado
                    melhor_chave = chave
                elif chave > melhor_chave:
                    melhor = estado
                    melhor_chave = chave
            except (requests.RequestException, KeyError, ValueError, TypeError):
                pass

        if melhor is not None:
            chave = (melhor["version"], melhor.get("term", 0))
            if chave > (self.state.version, self.state.term):
                return melhor
        return None

    def _send_heartbeat(self):
        for peer_id, url in self.other_peers.items():
            try:
                requests.post(
                    f"{url}/internal/heartbeat",
                    json={
                        "leader_id": self.node_id,
                        "version": self.state.version,
                        "term": self.state.term,
                    },
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
            except requests.RequestException:
                pass

    def receive_election(self, from_node_id: int):
        if self.is_leader():
            threading.Thread(target=self._announce_leader, daemon=True).start()
        elif from_node_id < self.node_id:
            threading.Thread(target=self.start_election, daemon=True).start()
        return {"ok": True, "node_id": self.node_id}

    def receive_coordinator(self, leader_id: int, version: int, term: int = 0):
        if not termo_aceito(self.state.term, term):
            return {"ok": False, "reason": "termo antigo"}

        if term > self.state.term:
            self.state.term = term
            self.pending = None
            self.salvar_estado()

        if leader_id == self.node_id:
            self.leader_id = self.node_id
            self.last_heartbeat = time.time()
            return {"ok": True}

        if leader_id < self.node_id and not self.is_leader():
            threading.Thread(target=self.start_election, daemon=True).start()
            return {"ok": True}

        if self.leader_id is None or leader_id >= self.leader_id:
            if self.leader_id != leader_id:
                self.log(f"lider agora e match-{leader_id}")
            self.leader_id = leader_id
            self.last_heartbeat = time.time()
        return {"ok": True}

    def receive_heartbeat(self, leader_id: int, version: int, term: int = 0):
        if not termo_aceito(self.state.term, term):
            return {"ok": False, "reason": "termo antigo"}

        if term > self.state.term:
            self.state.term = term
            self.pending = None
            self.salvar_estado()

        if leader_id == self.node_id:
            return {"ok": True}

        if leader_id < self.node_id and not self.is_leader():
            threading.Thread(target=self.start_election, daemon=True).start()
            return {"ok": True}

        if self.is_leader() and leader_id < self.node_id:
            return {"ok": True}

        if self.leader_id is None or leader_id >= self.leader_id or self.is_leader():
            if self.leader_id != leader_id:
                self.log(f"lider agora e match-{leader_id}")
            self.leader_id = leader_id
            self.last_heartbeat = time.time()

        if self.state.replication_paused:
            return {"ok": True}

        if should_apply(self.state.version, version):
            url = self.peers.get(leader_id)
            if url is None:
                return {"ok": True}
            try:
                resposta = requests.get(
                    f"{url}/internal/state",
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
                if resposta.status_code == 200:
                    estado = resposta.json()
                    with self.state.lock:
                        if self.state.apply(
                            estado["version"], estado["matches"]
                        ):
                            self.salvar_estado()
                            self.log(
                                f"estado sincronizado na versao "
                                f"{estado['version']}"
                            )
            except (requests.RequestException, KeyError, ValueError):
                pass
        return {"ok": True}

    def prepare_replication(self, partidas: dict, versao: int) -> bool:
        acks = 1
        for peer_id, url in self.other_peers.items():
            try:
                resposta = requests.post(
                    f"{url}/internal/prepare",
                    json={
                        "leader_id": self.node_id,
                        "term": self.state.term,
                        "version": versao,
                        "matches": partidas,
                    },
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
                if (
                    resposta.status_code == 200
                    and resposta.json().get("prepared")
                ):
                    acks += 1
            except (requests.RequestException, ValueError):
                pass

        necessario = majority(len(self.peers))
        self.log(
            f"prepare da versao {versao} confirmado em "
            f"{acks}/{len(self.peers)} nos"
        )
        if acks < necessario:
            REPLICATION_FAILURES.labels(
                "match-service", f"match-{self.node_id}"
            ).inc()
        return acks >= necessario

    def commit_replication(self, versao: int) -> bool:
        acks = 1
        for peer_id, url in self.other_peers.items():
            try:
                resposta = requests.post(
                    f"{url}/internal/commit",
                    json={
                        "leader_id": self.node_id,
                        "term": self.state.term,
                        "version": versao,
                    },
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
                if (
                    resposta.status_code == 200
                    and resposta.json().get("committed")
                ):
                    acks += 1
            except (requests.RequestException, ValueError):
                pass

        necessario = majority(len(self.peers))
        self.log(
            f"commit da versao {versao} confirmado em "
            f"{acks}/{len(self.peers)} nos"
        )
        if acks < necessario:
            REPLICATION_FAILURES.labels(
                "match-service", f"match-{self.node_id}"
            ).inc()
        return acks >= necessario

    def abort_replication(self, versao: int):
        for peer_id, url in self.other_peers.items():
            try:
                requests.post(
                    f"{url}/internal/abort",
                    json={
                        "leader_id": self.node_id,
                        "term": self.state.term,
                        "version": versao,
                    },
                    headers=self._headers(),
                    timeout=REQUEST_TIMEOUT,
                )
            except requests.RequestException:
                pass

    def receive_prepare(
        self, termo: int, versao: int, partidas: dict, leader_id: int
    ):
        if not termo_aceito(self.state.term, termo):
            return {"prepared": False, "reason": "termo antigo"}

        if self.state.replication_paused:
            return {"prepared": False, "reason": "replicacao pausada"}

        if termo > self.state.term:
            self.state.term = termo
            self.pending = None
            self.salvar_estado()

        if should_apply(self.state.version, versao):
            self.pending = {
                "term": termo,
                "version": versao,
                "matches": partidas,
                "leader_id": leader_id,
            }
            return {"prepared": True, "version": self.state.version}

        return {
            "prepared": True,
            "version": self.state.version,
            "already_applied": True,
        }

    def receive_commit(self, termo: int, versao: int):
        if not termo_aceito(self.state.term, termo):
            return {"committed": False, "reason": "termo antigo"}

        if self.state.replication_paused:
            return {"committed": False, "reason": "replicacao pausada"}

        if not should_apply(self.state.version, versao):
            return {
                "committed": True,
                "version": self.state.version,
                "already_applied": True,
            }

        if (
            self.pending is None
            or self.pending["term"] != termo
            or self.pending["version"] != versao
        ):
            return {"committed": False, "reason": "sem preparo"}

        with self.state.lock:
            aplicado = self.state.apply(versao, self.pending["matches"])
            if aplicado:
                self.salvar_estado()

        self.pending = None

        if aplicado:
            self.log(
                f"estado confirmado na versao {versao} (termo {termo})"
            )
        return {"committed": aplicado, "version": self.state.version}

    def receive_abort(self, termo: int, versao: int):
        if (
            self.pending is not None
            and self.pending["term"] == termo
            and self.pending["version"] == versao
        ):
            self.pending = None
        return {"aborted": True}
