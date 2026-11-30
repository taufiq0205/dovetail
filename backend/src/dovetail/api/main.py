import uvicorn

from dovetail.api.app import create_app
from dovetail.settings import get_settings


def run() -> None:
    settings = get_settings()
    uvicorn.run(create_app(), host=settings.host, port=settings.port)
