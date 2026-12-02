import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    host: str = "0.0.0.0"
    port: int = 7777
    tick_rate: int = 20
    db_path: str = "data/runtime/haelion.db"
    max_message_bytes: int = 65536
    data_dir: str = "shared/data"
    dev_cheats: bool = False
    max_conn_per_ip: int = 8
    max_connections: int = 200
    handshake_timeout_s: float = 10.0
    ip_limit_loopback: bool = False

    @classmethod
    def from_env(cls) -> "Config":
        d = cls()
        return cls(
            host=os.environ.get("HAELION_HOST", d.host),
            port=int(os.environ.get("HAELION_PORT", d.port)),
            tick_rate=int(os.environ.get("HAELION_TICK_RATE", d.tick_rate)),
            db_path=os.environ.get("HAELION_DB_PATH", d.db_path),
            max_message_bytes=int(os.environ.get("HAELION_MAX_MESSAGE_BYTES", d.max_message_bytes)),
            data_dir=os.environ.get("HAELION_DATA_DIR", d.data_dir),
            dev_cheats=os.environ.get("HAELION_DEV_CHEATS") == "1",
            max_conn_per_ip=int(os.environ.get("HAELION_MAX_CONN_PER_IP", d.max_conn_per_ip)),
            max_connections=int(os.environ.get("HAELION_MAX_CONNECTIONS", d.max_connections)),
            handshake_timeout_s=float(os.environ.get("HAELION_HANDSHAKE_TIMEOUT_S", d.handshake_timeout_s)),
            ip_limit_loopback=os.environ.get("HAELION_IP_LIMIT_LOOPBACK") == "1",
        )
