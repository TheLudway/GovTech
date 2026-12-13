from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict

GENESIS_HASH = "0" * 64


class BitacoraEntradaDTO(BaseModel):
    """Entrada inmutable de la Bitácora Auditable de solo anexado (ADR-0002)."""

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
) -> str:
    payload = {
        "seq": seq,
        "fecha": fecha,
        "tipo_evento": tipo_evento,
        "responsable": responsable,
        "validacion_id": validacion_id,
        "resumen": resumen,
        "evidencia_ref": evidencia_ref,
        "prev_hash": prev_hash,
    }
    canonico = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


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
        validacion_id: str,
        resumen: str,
        evidencia_ref: str,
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
        )
        self._entradas.append(entrada)
        return entrada

    def entradas(self) -> list[BitacoraEntradaDTO]:
        return list(self._entradas)

    def verificar_integridad(self) -> bool:
        expected_prev_hash = GENESIS_HASH
        for idx, entrada in enumerate(self._entradas):
            if entrada.seq != idx + 1:
                return False
            if entrada.prev_hash != expected_prev_hash:
                return False
            expected_hash = _calcular_hash(
                seq=entrada.seq,
                fecha=entrada.fecha,
                tipo_evento=entrada.tipo_evento,
                responsable=entrada.responsable,
                validacion_id=entrada.validacion_id,
                resumen=entrada.resumen,
                evidencia_ref=entrada.evidencia_ref,
                prev_hash=entrada.prev_hash,
            )
            if entrada.hash != expected_hash:
                return False
            expected_prev_hash = entrada.hash
        return True
