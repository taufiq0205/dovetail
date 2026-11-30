from pathlib import Path

from pydantic import BaseModel, Field

# backend/src/dovetail/settings.py -> workspace root
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseModel):
    data_dir: Path = WORKSPACE_ROOT / "data"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    frontend_origin: str = "http://localhost:3000"


def get_settings() -> Settings:
    """Build settings from the environment; DOVETAIL_DATA_DIR overrides data_dir."""
    import os

    overrides = {
        k: v
        for k, v in {
            "data_dir": os.environ.get("DOVETAIL_DATA_DIR"),
            "host": os.environ.get("DOVETAIL_HOST"),
            "port": os.environ.get("DOVETAIL_PORT"),
            "frontend_origin": os.environ.get("DOVETAIL_FRONTEND_ORIGIN"),
        }.items()
        if v
    }
    return Settings(**overrides)
