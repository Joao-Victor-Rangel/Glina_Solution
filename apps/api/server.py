"""Entrypoint ASGI com a configuração de CORS da implantação."""

import os
import re
from ipaddress import IPv4Address, IPv6Address
from urllib.parse import urlsplit

from starlette.middleware.cors import CORSMiddleware

from glina_api.main import app as api


def _serialized_origin(origin: str) -> str:
    url = urlsplit(origin)
    host = url.hostname
    if url.scheme not in ("http", "https") or not host:
        raise ValueError

    if ":" in host and "%" not in host:
        host = f"[{IPv6Address(host).compressed}]"
    elif re.fullmatch(r"[a-z0-9_-]+(?:\.[a-z0-9_-]+)*\.?", host):
        last_label = host.removesuffix(".").rsplit(".", 1)[-1]
        if last_label.isdecimal() or re.fullmatch(r"0x[0-9a-f]*", last_label):
            host = str(IPv4Address(host))
    else:
        raise ValueError

    port = url.port
    default_port = 443 if url.scheme == "https" else 80
    authority = host if port is None or port == default_port else f"{host}:{port}"
    return f"{url.scheme}://{authority}"


def configured_origins() -> list[str]:
    origins = [part.strip() for part in os.getenv("CORS_ORIGINS", "").split(",") if part.strip()]
    for origin in origins:
        try:
            if origin == _serialized_origin(origin):
                continue
        except ValueError:
            pass
        raise ValueError("CORS_ORIGINS deve conter origens HTTP(S) na forma serializada pelo navegador.")
    return origins


app = CORSMiddleware(
    api,
    allow_origins=configured_origins(),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
