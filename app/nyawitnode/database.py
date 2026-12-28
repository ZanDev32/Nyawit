from types import SimpleNamespace
import json

from app.db import crud, GetDB
from app.models.node import NodeStatus

AETHERIA_INBOUND = {
    "tag": "Aetheria",
    "protocol": "aetheria",
    "server_address": "202.73.4.145",
    "port": 3479,
    "network": "udp",
    "tls": "tls",
    "sni": ["bing.com"],
    "pin_sha256": "3b1d49dcb336ba7bdd9b33680d45981885487cd4e24a05ab6119f4e2bca41f40",
    "header_type": "webrtc",
}


class NyawitNodeDB:
    def list_users(self):
        with GetDB() as db:
            relations = crud.get_node_users(db, self.id)
            users = dict()
            for rel in relations:
                if not users.get(rel[0]):
                    users[rel[0]] = dict(
                        username=rel[1], id=rel[0], key=rel[2], inbounds=[]
                    )
                users[rel[0]]["inbounds"].append(rel[3].tag)
        return list(users.values())

    def store_backends(self, backends):
        inbounds = [
            inbound for backend in backends for inbound in backend.inbounds
        ]
        if self.id == 1:
            # Aetheria runs beside the primary node on this host.
            inbounds.append(
                SimpleNamespace(
                    tag=AETHERIA_INBOUND["tag"],
                    config=json.dumps(AETHERIA_INBOUND),
                )
            )
        with GetDB() as db:
            crud.ensure_node_backends(db, backends, self.id)
            crud.ensure_node_inbounds(db, inbounds, self.id)

    def set_status(self, status: NodeStatus, message: str | None = None):
        with GetDB() as db:
            crud.update_node_status(db, self.id, status, message)
