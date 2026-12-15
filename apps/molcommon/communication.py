from enum import Enum

INTERFACE_IPC: dict = {
    "name": "libipc interface",
    "is_stable": False,  # This back-end is experimental
}

INTERFACE_SOCKET_NETWORKING: dict = {
    "name": "TCP socket networking",
    "is_stable": True,
}


class MolecularInputOutputMode(Enum):
    CONSUMER = 0
    PRODUCER = 1
