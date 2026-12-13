from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MAX_PB = 10_000  # 100 % en puntos básicos (1 % = 100 pb), igual que front/src/app/rubros/rubros.domain.ts

EstadoRubro = Literal["DENTRO_DEL_TOPE", "SOBRE_TOPE"]


class CrearRubroRequest(BaseModel):
    """Solicitud del Coordinador para asociar un Rubro con su porcentaje máximo de la Bolsa Total."""

    emergencia_id: str = Field(min_length=3, max_length=200)
    codigo: str = Field(min_length=3, max_length=50, description="Ej. RUB-AGUA")
    nombre: str = Field(min_length=3, max_length=200)
    porcentaje_pb: int = Field(ge=0, le=MAX_PB)
    asignado: int = Field(default=0, ge=0, description="Valor ya comprometido en el Rubro, si aplica")
    responsable: str = Field(min_length=3, max_length=200)


class ReasignarRubroRequest(BaseModel):
    """Mueve puntos porcentuales entre dos Rubros, o desde/hacia la reserva sin distribuir."""

    origen: str = Field(min_length=3, max_length=50, description="Código del Rubro o 'RESERVA'")
    destino: str = Field(min_length=3, max_length=50, description="Código del Rubro o 'RESERVA'")
    puntos_pb: int = Field(gt=0, le=MAX_PB)
    motivo: str = Field(min_length=10, max_length=1000, description="Justificación auditable del cambio")
    responsable: str = Field(min_length=3, max_length=200)


class RubroRegistroDTO(BaseModel):
    """Lo que persiste de un Rubro. El Tope, el Cupo Disponible y el estado se calculan en vivo
    contra la Bolsa Total vigente: nunca se guardan, para no quedar desactualizados."""

    emergencia_id: str
    codigo: str
    nombre: str
    porcentaje_pb: int
    asignado: int
    creado_por: str
    fecha_creacion: str
    bitacora_seqs: list[int] = Field(default_factory=list)


class RubroDTO(RubroRegistroDTO):
    """Rubro con su Tope, Cupo Disponible y estado calculados contra la Bolsa Total vigente."""

    bolsa_total_cop: int
    tope_cop: int
    cupo_disponible_cop: int
    exceso_cop: int
    estado: EstadoRubro


class ResumenRubrosDTO(BaseModel):
    """Resumen de la distribución de porcentajes de una Emergencia."""

    emergencia_id: str
    bolsa_total_cop: int
    distribuido_pb: int
    reserva_pb: int
    reserva_cop: int


class SugerenciaReasignacionDTO(BaseModel):
    """Origen candidato para mover puntos porcentuales y cubrir un faltante de Cupo Disponible."""

    origen: str
    puntos_pb_sugeridos: int
    cupo_disponible_cop: int
