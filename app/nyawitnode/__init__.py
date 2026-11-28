"""stores nodes and provides entities to communicate with the nodes"""

from typing import Dict

from . import operations
from .base import NyawitNodeBase
from .grpcio import NyawitNodeGRPCIO
from .grpclib import NyawitNodeGRPCLIB

nodes: Dict[int, NyawitNodeBase] = {}


__all__ = [
    "nodes",
    "operations",
    "NyawitNodeGRPCIO",
    "NyawitNodeGRPCLIB",
    "NyawitNodeBase",
]
