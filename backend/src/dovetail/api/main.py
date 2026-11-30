import uvicorn
from fastapi import FastAPI

from dovetail.settings import get_settings

app = FastAPI(title="Dovetail")


def run() -> None:
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)
