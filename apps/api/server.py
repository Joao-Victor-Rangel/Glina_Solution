"""Entrypoint ASGI com a configuração de CORS da implantação."""

import os
from urllib.parse import urlsplit

from starlette.middleware.cors import CORSMiddleware

from glina_api.main import app as api


def configured_origins() -> list[str]:
    origins = [part.strip() for part in os.getenv("CORS_ORIGINS", "").split(",") if part.strip()]
    for origin in origins:
        url = urlsplit(origin)
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username is not None
            or url.path
            or url.query
            or url.fragment
            or "*" in origin
        ):
            raise ValueError("CORS_ORIGINS deve conter origens HTTP(S) explícitas, sem caminhos.")
    return origins


app = CORSMiddleware(
    api,
    allow_origins=configured_origins(),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
