import asyncio
import logging
from collections import defaultdict
from typing import TYPE_CHECKING

from app import nyawitnode
from app.db import GetDB, crud
from .grpcio import NyawitNodeGRPCIO
from .grpclib import NyawitNodeGRPCLIB
from ..models.node import NodeConnectionBackend
from ..models.user import User

if TYPE_CHECKING:
    from app.db import User as DBUser

logger = logging.getLogger(__name__)

async def resync_users(
    node_id: int | None = None, attempts: int = 6, delay: float = 5.0
) -> int:
    """Re-add DB users to the running node, retrying while it boots.

    Xray holds inbound users in memory only, so any backend restart (panel
    deploy, routing push, crash recovery) silently drops every account until
    the next user edit. Right after a node start its gRPC/API may still be
    coming up, hence the retries.
    """
    for attempt in range(1, attempts + 1):
        pushed = await _resync_once(node_id)
        if pushed:
            logger.info("resynced %s user/node pairs", pushed)
            return pushed
        if attempt < attempts:
            logger.info("no users resynced (attempt %s), retrying", attempt)
            await asyncio.sleep(delay)
    return 0


async def _resync_once(node_id: int | None = None) -> int:
    pushed = 0
    with GetDB() as db:
        users = crud.get_users(db=db)
        for db_user in users:
            tags_by_node = defaultdict(list)
            for inb in db_user.inbounds:
                if node_id is None or inb.node_id == node_id:
                    tags_by_node[inb.node_id].append(inb.tag)
            for nid, tags in tags_by_node.items():
                node = nyawitnode.nodes.get(nid)
                if node is None or not tags:
                    continue
                try:
                    await node.update_user(
                        user=User.model_validate(db_user), inbounds=tags
                    )
                    pushed += 1
                except Exception as exc:
                    logger.warning(
                        "user resync failed for %s: %s", db_user.username, exc
                    )
    return pushed


def update_user(
    user: "DBUser", old_inbounds: set | None = None, remove: bool = False
):
    """updates a user on all related nodes"""
    if old_inbounds is None:
        old_inbounds = set()

    node_inbounds = defaultdict(list)
    if remove:
        for inb in user.inbounds:
            node_inbounds[inb.node_id]
    else:
        for inb in user.inbounds:
            node_inbounds[inb.node_id].append(inb.tag)

    for inb in old_inbounds:
        node_inbounds[inb[0]]

    for node_id, tags in node_inbounds.items():
        if nyawitnode.nodes.get(node_id):
            asyncio.ensure_future(
                nyawitnode.nodes[node_id].update_user(
                    user=User.model_validate(user), inbounds=tags
                )
            )


async def remove_user(user: "DBUser"):
    node_ids = set(inb.node_id for inb in user.inbounds)

    for node_id in node_ids:
        if nyawitnode.nodes.get(node_id):
            asyncio.ensure_future(
                nyawitnode.nodes[node_id].update_user(user=user, inbounds=[])
            )


async def remove_node(node_id: int):
    if node_id in nyawitnode.nodes:
        await nyawitnode.nodes[node_id].stop()
        del nyawitnode.nodes[node_id]


async def add_node(db_node, certificate):
    await remove_node(db_node.id)
    if db_node.connection_backend == NodeConnectionBackend.grpcio:
        node = NyawitNodeGRPCIO(
            db_node.id,
            db_node.address,
            db_node.port,
            usage_coefficient=db_node.usage_coefficient,
        )
    else:
        node = NyawitNodeGRPCLIB(
            db_node.id,
            db_node.address,
            db_node.port,
            certificate.key,
            certificate.certificate,
            usage_coefficient=db_node.usage_coefficient,
        )
    nyawitnode.nodes[db_node.id] = node


__all__ = ["update_user", "add_node", "remove_node"]
