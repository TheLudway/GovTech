from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EstadoValidacion = Literal[
    "VALIDADO",
    "VALIDADO CON TOPE REDUCIDO",
    "PENDIENTE DE REVISIÓN HUMANA",
    "RECHAZADO",
]

RegimenContractual = Literal[
    "LEY_80_ESTATUTO_GENERAL",
    "LEY_1523_DERECHO_PRIVADO",
    "DERECHO_PRIVADO_NO_ESTATAL",
    "SIN_DETERMINAR",
]

EstadoRegimen = Literal[
    "DEFINIDO",
    "SIN_RESOLVER",
    "CONTRADICTORIO",
]

ActorTipo = Literal[
    "PUBLICO",
    "PATRIMONIO_AUTONOMO",
    "PRIVADO",
    "ONG",
    "COOPERANTE",
]

OrigenFondos = Literal[
    "PUBLICO",
    "PRIVADO",
    "MIXTO",
    "COOPERACION",
]

ModalidadContratacion = Literal[
    "CONTRATACION_DIRECTA",
    "LICITACION_PUBLICA",
    "SELECCION_ABREVIADA",
    "MINIMA_CUANTIA",
    "DERECHO_PRIVADO_EMERGENCIA",
    "OTRA",
]


class ContextoOperacionDTO(BaseModel):
    """Contexto operativo de un gasto de la Emergencia para determinar el Régimen Contractual Aplicable."""

    emergencia_id: str
    actor_id: str
    actor_tipo: ActorTipo
    origen_fondos: OrigenFondos
    proposito_gasto: str
    rubro_id: str
    modalidad: ModalidadContratacion
    regimen_declarado: RegimenContractual | None = None
    fundamento_regimen: str | None = None


class CrearValidacionRequest(BaseModel):
    """Solicitud para iniciar una Validación de Proveedor capturando el Régimen Contractual Aplicable."""

    proveedor_id: str
    proveedor_documento: str
    contexto: ContextoOperacionDTO
    responsable: str = "Actor"


class ResolverRegimenRequest(BaseModel):
    """Decisión de Revisión Humana del Coordinador para resolver un régimen contractual pendiente o contradictorio."""

    responsable: str
    regimen_aplicable: RegimenContractual
    fundamento: str
    motivo: str
    evidencia_ref: str
    fecha: str | None = None


class ResolucionHumanaRegistroDTO(BaseModel):
    """Registro auditable de una decisión de Revisión Humana sin sobrescribir el estado previo."""

    etapa: str
    estado_previo: str
    regimen_previo: RegimenContractual
    nuevo_estado: str
    regimen_nuevo: RegimenContractual
    responsable: str
    motivo: str
    evidencia_ref: str
    fecha: str


class ValidacionProveedorDTO(BaseModel):
    """Estado de Validación de Proveedor para una operación concreta (nunca autoriza el giro ni la Asignación)."""

    validacion_id: str
    proveedor_id: str
    proveedor_documento: str
    contexto: ContextoOperacionDTO
    estado_regimen: EstadoRegimen
    regimen_aplicable: RegimenContractual
    exento_rup: bool
    requiere_renovacion_rues_vigente: bool
    estado_validacion: EstadoValidacion
    bloquea_asignacion: bool
    autoriza_operacion: Literal[False] = False
    motivos_pendientes: list[str] = Field(default_factory=list)
    alertas_no_bloqueantes: list[str] = Field(default_factory=list)
    historial_resoluciones: list[ResolucionHumanaRegistroDTO] = Field(default_factory=list)
    bitacora_seqs: list[int] = Field(default_factory=list)
