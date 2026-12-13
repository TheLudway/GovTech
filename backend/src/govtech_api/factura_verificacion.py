from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel

ResultadoDian = Literal["CONFIRMADO", "RECHAZADO"]


class VerificacionExternaError(Exception):
    """La fuente externa (DIAN o SECOP) falló o no respondió (ADR-0004): nunca se reemplaza en
    silencio por un resultado inventado; quien llama debe dejar la verificación en PENDIENTE."""


class ResultadoDianDTO(BaseModel):
    cufe: str
    estado: ResultadoDian
    valor_dian_cop: int | None = None


class ReferenciaSecopDTO(BaseModel):
    concepto: str
    referencia_precio_cop: int
    cupo_restante_cop: int
    tope_maximo_cop: int
    contrato_existe: bool


class FacturaVerificacionGateway(Protocol):
    """Verificación Externa de una Factura ante DIAN (por CUFE) y SECOP (referencia de mercado)."""

    async def verificar_dian(self, cufe: str) -> ResultadoDianDTO: ...

    async def consultar_referencia_secop(self, concepto: str) -> ReferenciaSecopDTO: ...


class SimuladaFacturaVerificacionGateway:
    """Simula DIAN y SECOP con datos sintéticos claramente identificados como tales (ADR-0004,
    RETO.md: "deben simularse" porque ninguna admite integración libre). Un CUFE o concepto fuera
    de este catálogo hace fallar la consulta — nunca inventa un resultado para lo desconocido."""

    _CUFES: dict[str, ResultadoDianDTO] = {
        "B" * 96: ResultadoDianDTO(cufe="B" * 96, estado="CONFIRMADO", valor_dian_cop=8_128_180),
        "C" * 96: ResultadoDianDTO(cufe="C" * 96, estado="RECHAZADO", valor_dian_cop=None),
    }
    _REFERENCIAS: dict[str, ReferenciaSecopDTO] = {
        "licencia de software idea": ReferenciaSecopDTO(
            concepto="licencia de software idea",
            referencia_precio_cop=100_000_000,
            cupo_restante_cop=200_000_000,
            tope_maximo_cop=500_000_000,
            contrato_existe=True,
        ),
        "cemento": ReferenciaSecopDTO(
            concepto="cemento",
            referencia_precio_cop=135_000_000,
            cupo_restante_cop=50_000_000,
            tope_maximo_cop=200_000_000,
            contrato_existe=True,
        ),
    }

    async def verificar_dian(self, cufe: str) -> ResultadoDianDTO:
        resultado = self._CUFES.get(cufe.strip().upper())
        if resultado is None:
            raise VerificacionExternaError(f"DIAN no tiene registro simulado del CUFE '{cufe}'.")
        return resultado

    async def consultar_referencia_secop(self, concepto: str) -> ReferenciaSecopDTO:
        referencia = self._REFERENCIAS.get(concepto.strip().lower())
        if referencia is None:
            raise VerificacionExternaError(f"SECOP no tiene referencia simulada para '{concepto}'.")
        return referencia
