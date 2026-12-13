from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol, runtime_checkable

from fastapi import HTTPException


@runtime_checkable
class _ErrorConDetalle(Protocol):
    def to_detail(self) -> dict[str, object]: ...


@contextmanager
def ejecutar_servicio() -> Iterator[None]:
    """Traduce errores de dominio de un servicio a códigos HTTP, para toda la plataforma.

    Un `ValueError` que además define `to_detail()` (p. ej. para adjuntar sugerencias u otros
    datos estructurados) usa ese detalle en vez de aplanarlo a `str(exc)`.
    """
    try:
        yield
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        detalle: str | dict[str, object] = exc.to_detail() if isinstance(exc, _ErrorConDetalle) else str(exc)
        raise HTTPException(status_code=422, detail=detalle) from exc
