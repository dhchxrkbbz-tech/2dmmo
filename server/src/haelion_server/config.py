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
        )
