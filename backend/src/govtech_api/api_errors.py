from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException


@contextmanager
def ejecutar_servicio() -> Iterator[None]:
    """Traduce errores de dominio de un servicio a códigos HTTP, para toda la plataforma."""
    try:
        yield
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
