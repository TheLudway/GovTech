from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from govtech_api.control_previo_schemas import ActorTipo

TipoDocumentoSoporte = Literal["CDP", "CERTIFICACION_FIDUCIARIA", "ACTA_CONVENIO_DONACION"]

EstadoCompromiso = Literal[
    "PENDIENTE_TASA",
    "PENDIENTE_APROBACION",
    "VERIFICADO",
    "RECHAZADO",
]


class DocumentoSoporteDTO(BaseModel):
    """Documento que respalda un Compromiso Presupuestal (CDP, certificación fiduciaria o acta/convenio)."""

    tipo: TipoDocumentoSoporte
    referencia: str = Field(min_length=3, max_length=300)


class RegistrarActorRequest(BaseModel):
    """Solicitud de alta de un Actor con su perfil institucional."""

    emergencia_id: str = Field(min_length=3, max_length=200)
    nombre: str = Field(min_length=3, max_length=300)
    tipo: ActorTipo
    identificador: str = Field(min_length=3, max_length=50, description="NIT u otro identificador institucional")
    perfil_institucional: str = Field(min_length=3, max_length=2000)
    responsable: str = Field(min_length=3, max_length=200)


class ActorDTO(BaseModel):
    """Perfil institucional de un Actor registrado en una Emergencia."""

    actor_id: str
    emergencia_id: str
    nombre: str
    tipo: ActorTipo
    identificador: str
    perfil_institucional: str
    registrado_por: str
    fecha_registro: str
    bitacora_seqs: list[int] = Field(default_factory=list)


class CargarCompromisoRequest(BaseModel):
    """Solicitud para cargar un Compromiso Presupuestal de un Actor ya registrado."""

    monto: int = Field(gt=0, description="Monto en la moneda original del compromiso")
    moneda: str = Field(default="COP", min_length=3, max_length=3, description="Código ISO 4217, ej. COP, USD, EUR")
    tasa_cambio: float | None = Field(default=None, gt=0)
    fuente_tasa: str | None = None
    fecha_tasa: str | None = None
    documento_soporte: DocumentoSoporteDTO
    cargado_por: str = Field(min_length=3, max_length=200)


class RegistrarTasaCambioRequest(BaseModel):
    """Decisión del Coordinador que registra la tasa oficial faltante de un Compromiso en moneda extranjera."""

    tasa_cambio: float = Field(gt=0)
    fuente_tasa: str = Field(min_length=3, max_length=200)
    fecha_tasa: str = Field(min_length=4, max_length=10)
    responsable: str = Field(min_length=3, max_length=200)


class AprobarCompromisoRequest(BaseModel):
    """Aprobación de un Compromiso Presupuestal por un usuario distinto de quien lo cargó (ADR-0005)."""

    aprobado_por: str = Field(min_length=3, max_length=200)


class RechazarCompromisoRequest(BaseModel):
    """Rechazo motivado de un Compromiso Presupuestal."""

    responsable: str = Field(min_length=3, max_length=200)
    motivo: str = Field(min_length=3, max_length=1000)


class CompromisoPresupuestalDTO(BaseModel):
    """Compromiso Presupuestal de un Actor, pendiente, verificado o rechazado."""

    compromiso_id: str
    actor_id: str
    emergencia_id: str
    monto_original: int
    moneda_original: str
    tasa_cambio: float | None = None
    fuente_tasa: str | None = None
    fecha_tasa: str | None = None
    equivalente_cop: int | None = None
    documento_soporte: DocumentoSoporteDTO
    estado: EstadoCompromiso
    cargado_por: str
    fecha_carga: str
    aprobado_por: str | None = None
    fecha_aprobacion: str | None = None
    motivo_rechazo: str | None = None
    bitacora_seqs: list[int] = Field(default_factory=list)


class SaldoActorDTO(BaseModel):
    """Saldo Disponible del Actor: compromisos verificados menos reservas activas (ADR-0003)."""

    actor_id: str
    compromisos_verificados_cop: int
    reservas_activas_cop: int
    saldo_disponible_cop: int


class BolsaTotalDTO(BaseModel):
    """Bolsa Total vigente de la Emergencia: suma de Compromisos Presupuestales verificados."""

    emergencia_id: str
    bolsa_total_cop: int
