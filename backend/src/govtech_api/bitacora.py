from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

GENESIS_HASH = "0" * 64

OrigenEvento = Literal["CONTROL_PREVIO", "PLATAFORMA"]
OrdenConsulta = Literal["asc", "desc"]


class BitacoraEntradaDTO(BaseModel):
    """Entrada inmutable de la Bitácora Auditable de solo anexado (ADR-0002).

    Es la única Bitácora de la plataforma: la escriben Control Previo (origen CONTROL_PREVIO)
    y el resto de módulos a través de POST /api/bitacora/eventos (origen PLATAFORMA).
    """

    model_config = ConfigDict(frozen=True)

    seq: int
    fecha: str
    tipo_evento: str
    responsable: str
    validacion_id: str
    resumen: str
    evidencia_ref: str
    prev_hash: str
    hash: str
    origen: OrigenEvento = "CONTROL_PREVIO"
    emergencia_id: str | None = None
    motivo: str | None = None
    datos: dict[str, JsonValue] | None = None


class IntegridadBitacoraDTO(BaseModel):
    """Resultado de recalcular toda la cadena de huellas."""

    integra: bool
    total_entradas: int
    seq_alterada: int | None = None
    ultimo_hash: str


def _calcular_hash(
    *,
    seq: int,
    fecha: str,
    tipo_evento: str,
    responsable: str,
    validacion_id: str,
    resumen: str,
    evidencia_ref: str,
    prev_hash: str,
    origen: str = "CONTROL_PREVIO",
    emergencia_id: str | None = None,
    motivo: str | None = None,
    datos: dict[str, JsonValue] | None = None,
) -> str:
    # Todos los campos de la entrada, salvo la propia huella, entran en el cálculo:
    # alterar cualquiera de ellos rompe la cadena desde esa entrada.
    payload = {
        "seq": seq,
        "fecha": fecha,
        "tipo_evento": tipo_evento,
        "responsable": responsable,
        "validacion_id": validacion_id,
        "resumen": resumen,
        "evidencia_ref": evidencia_ref,
        "prev_hash": prev_hash,
        "origen": origen,
        "emergencia_id": emergencia_id,
        "motivo": motivo,
        "datos": datos,
    }
    canonico = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _hash_de(entrada: BitacoraEntradaDTO) -> str:
    return _calcular_hash(
        seq=entrada.seq,
        fecha=entrada.fecha,
        tipo_evento=entrada.tipo_evento,
        responsable=entrada.responsable,
        validacion_id=entrada.validacion_id,
        resumen=entrada.resumen,
        evidencia_ref=entrada.evidencia_ref,
        prev_hash=entrada.prev_hash,
        origen=entrada.origen,
        emergencia_id=entrada.emergencia_id,
        motivo=entrada.motivo,
        datos=entrada.datos,
    )


class BitacoraAuditable:
    """Bitácora auditable en memoria, de solo anexado y enlazada con SHA-256."""

    def __init__(self) -> None:
        self._entradas: list[BitacoraEntradaDTO] = []

    def registrar(
        self,
        *,
        fecha: str,
        tipo_evento: str,
        responsable: str,
        validacion_id: str = "",
        resumen: str,
        evidencia_ref: str = "",
        origen: OrigenEvento = "CONTROL_PREVIO",
        emergencia_id: str | None = None,
        motivo: str | None = None,
        datos: dict[str, JsonValue] | None = None,
    ) -> BitacoraEntradaDTO:
        seq = len(self._entradas) + 1
        prev_hash = self._entradas[-1].hash if self._entradas else GENESIS_HASH
        entry_hash = _calcular_hash(
            seq=seq,
            fecha=fecha,
            tipo_evento=tipo_evento,
            responsable=responsable,
            validacion_id=validacion_id,
            resumen=resumen,
            evidencia_ref=evidencia_ref,
            prev_hash=prev_hash,
            origen=origen,
            emergencia_id=emergencia_id,
            motivo=motivo,
            datos=datos,
        )
        entrada = BitacoraEntradaDTO(
            seq=seq,
            fecha=fecha,
            tipo_evento=tipo_evento,
            responsable=responsable,
            validacion_id=validacion_id,
            resumen=resumen,
            evidencia_ref=evidencia_ref,
            prev_hash=prev_hash,
            hash=entry_hash,
            origen=origen,
            emergencia_id=emergencia_id,
            motivo=motivo,
            datos=datos,
        )
        self._entradas.append(entrada)
        return entrada

    def entradas(self) -> list[BitacoraEntradaDTO]:
        return list(self._entradas)

    def primera_alterada(self) -> int | None:
        """Recalcula la cadena completa y devuelve el `seq` de la primera entrada que no cuadra.

        Detecta contenido editado (la huella no coincide), entradas borradas o reordenadas
        (el `seq` o el enlace al hash previo no coinciden). Devuelve None si la cadena está íntegra.
        """
        esperado_prev = GENESIS_HASH
        for idx, entrada in enumerate(self._entradas):
            if entrada.seq != idx + 1 or entrada.prev_hash != esperado_prev or entrada.hash != _hash_de(entrada):
                return entrada.seq
            esperado_prev = entrada.hash
        return None

    def verificar_integridad(self) -> bool:
        return self.primera_alterada() is None

    def integridad(self) -> IntegridadBitacoraDTO:
        alterada = self.primera_alterada()
        return IntegridadBitacoraDTO(
            integra=alterada is None,
            total_entradas=len(self._entradas),
            seq_alterada=alterada,
            ultimo_hash=self._entradas[-1].hash if self._entradas else GENESIS_HASH,
        )

    def consultar(
        self,
        *,
        tipos_evento: list[str] | None = None,
        origen: OrigenEvento | None = None,
        emergencia_id: str | None = None,
        desde: date | None = None,
        hasta: date | None = None,
        offset: int = 0,
        limit: int = 100,
        orden: OrdenConsulta = "desc",
    ) -> tuple[int, list[BitacoraEntradaDTO]]:
        """Filtra por tipo, origen, emergencia y fecha (día, inclusive) y devuelve (total, página)."""
        tipos = {t.strip() for t in tipos_evento or [] if t.strip()}
        desde_iso = desde.isoformat() if desde else None
        hasta_iso = hasta.isoformat() if hasta else None

        def coincide(e: BitacoraEntradaDTO) -> bool:
            dia = e.fecha[:10]
            return (
                (not tipos or e.tipo_evento in tipos)
                and (origen is None or e.origen == origen)
                and (emergencia_id is None or e.emergencia_id == emergencia_id)
                and (desde_iso is None or dia >= desde_iso)
                and (hasta_iso is None or dia <= hasta_iso)
            )

        filtradas = [e for e in self._entradas if coincide(e)]
        if orden == "desc":
            filtradas.reverse()
        return len(filtradas), filtradas[offset : offset + limit]
