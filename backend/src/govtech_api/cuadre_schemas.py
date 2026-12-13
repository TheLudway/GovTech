from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EstadoCondicion = Literal["CUMPLE", "ALERTA_PREVENTIVA", "BLOQUEO_DURO"]


class CondicionCuadreDTO(BaseModel):
    """Una de las 4 condiciones del Cuadre Permanente para una operación (ADR implícito en
    GLOSSARY.md: 'Cuadre Permanente')."""

    nombre: str
    estado: EstadoCondicion
    detalle: str


class RegistrarExcepcionCuadreRequest(BaseModel):
    """Excepción a una Alerta Preventiva, aprobada por el Actor y el Coordinador. Nunca aplica a un
    Bloqueo Duro."""

    justificacion: str = Field(min_length=10, max_length=1000)
    actor_responsable: str = Field(min_length=3, max_length=200)
    coordinador_responsable: str = Field(min_length=3, max_length=200)


class ExcepcionCuadreDTO(BaseModel):
    asignacion_id: str
    justificacion: str
    actor_responsable: str
    coordinador_responsable: str
    fecha: str
    bitacora_seqs: list[int] = Field(default_factory=list)


class CuadreDTO(BaseModel):
    """Cuadre Permanente de una operación (Asignación + sus Facturas y Constancias de Recibido).
    Se calcula en vivo en cada consulta: no se guarda, igual que el Tope/Cupo de un Rubro."""

    asignacion_id: str
    emergencia_id: str
    rubro_codigo: str
    monto_asignado_cop: int
    monto_facturado_cop: int
    monto_recibido_cop: int
    condiciones: list[CondicionCuadreDTO]
    bloqueos_duros: list[str]
    alertas_preventivas: list[str]
    excepcion: ExcepcionCuadreDTO | None
    autorizacion_giro_habilitada: bool


class RubroCuadreResumenDTO(BaseModel):
    """Cuadre por Rubro: cuántas operaciones están en regla, con alerta o bloqueadas."""

    emergencia_id: str
    rubro_codigo: str
    total_operaciones: int
    operaciones_en_regla: int
    operaciones_con_alerta: int
    operaciones_bloqueadas: int
    cuadres: list[CuadreDTO]
