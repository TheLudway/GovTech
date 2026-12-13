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

VigenciaEstadoConsulta = Literal["VIGENTE", "VENCIDA", "DESCONOCIDA"]

ResultadoConsultaLegal = Literal[
    "CONFIRMADO",
    "NO_ENCONTRADO",
    "IDENTIDAD_AMBIGUA",
    "FALLA_FUENTE",
]

TipoHallazgoLegal = Literal[
    "INHABILIDAD_LEGAL",
    "INVESTIGACION_PRELIMINAR",
    "HALLAZGO_AUDITORIA",
    "IMPUTACION_FISCAL",
    "ACUSACION_PENAL",
    "NOTICIA_ADVERSA",
]

CriterioTopeReducido = Literal["INSCRIPCION_TARDIA", "TRAYECTORIA_LIMITADA"]

DecisionHumanaValidacion = Literal[
    "VALIDADO",
    "VALIDADO CON TOPE REDUCIDO",
    "RECHAZADO",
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


class RegistroConsultaLegalDTO(BaseModel):
    """Registro auditable y minimizado de una consulta de identidad o requisito legal."""

    fuente: str
    identificador_consultado: str
    metodo: str
    fecha_consulta: str
    vigencia_estado: VigenciaEstadoConsulta
    resultado: ResultadoConsultaLegal
    referencia_evidencia: str


class InhabilidadLegalInputDTO(BaseModel):
    """Señal o hallazgo legal aportado para evaluación de Bloqueo Duro vs. Revisión Humana."""

    fuente_oficial_vigente: bool
    identidad_inequivoca: bool
    aplicable_al_regimen: bool
    en_firme: bool
    requiere_firmeza: bool
    tipo_hallazgo: TipoHallazgoLegal
    referencia_evidencia: str


class VerificarLegalRequest(BaseModel):
    """Solicitud para verificar identidad, RUES/RUP, falsedad e inhabilidades legales."""

    tiene_rup: bool | None = None
    identidad_ambigua: bool = False
    respuesta_rues_vencida: bool = False
    falsedad_documental_confirmada: bool = False
    evidencia_falsedad_ref: str | None = None
    hallazgos_legales: list[InhabilidadLegalInputDTO] = Field(default_factory=list)
    consultar_rues: bool = True
    responsable: str = "Sistema / Control Previo"


class PoliticaTopeIndividualDTO(BaseModel):
    """Política explícita, versionada y prospectiva para antigüedad, trayectoria y Tope Individual."""

    version: str
    vigente_desde: str
    umbral_antiguedad_dias: int = Field(ge=0)
    minimo_contratos_acreditados: int = Field(ge=0)
    tope_inscripcion_tardia_cop: int = Field(gt=0)
    tope_trayectoria_limitada_cop: int = Field(gt=0)
    responsable: str
    motivo: str


class CrearPoliticaTopeRequest(BaseModel):
    """Solicitud para registrar una nueva versión prospectiva de política de Tope Individual."""

    version: str
    vigente_desde: str
    umbral_antiguedad_dias: int = Field(ge=0)
    minimo_contratos_acreditados: int = Field(ge=0)
    tope_inscripcion_tardia_cop: int = Field(gt=0)
    tope_trayectoria_limitada_cop: int = Field(gt=0)
    responsable: str
    motivo: str


class EvidenciaExperienciaAlternativaDTO(BaseModel):
    """Evidencia alternativa de experiencia acreditada fuera de SECOP."""

    procedencia: str
    referencia: str
    contratos_acreditados: int = Field(ge=0)
    verificada: bool


class EvaluarTrayectoriaRequest(BaseModel):
    """Solicitud para evaluar trayectoria, SECOP/PEP y señales contextuales de riesgo del Proveedor."""

    evidencia_alternativa: list[EvidenciaExperienciaAlternativaDTO] = Field(default_factory=list)
    inscripcion_tardia: bool = False
    ciiu_incongruente: bool = False
    posible_conflicto_interes: bool = False
    consultar_secop_y_pep: bool = True
    responsable: str = "Sistema / Control Previo"


class ResolverRevisionHumanaRequest(BaseModel):
    """Decisión motivada de Revisión Humana del Coordinador sobre trayectoria o señales de riesgo."""

    responsable: str
    decision: DecisionHumanaValidacion
    motivo: str
    evidencia_ref: str
    fecha: str | None = None
    criterio_tope_reducido: CriterioTopeReducido | None = None
    confirmar_inhabilidad_o_falsedad: bool = False


class RegistrarAsignacionProveedorRequest(BaseModel):
    """Registro de monto asignado a un Proveedor en una Emergencia para calcular su acumulado."""

    emergencia_id: str
    proveedor_documento: str
    monto_cop: int = Field(gt=0)
    responsable: str = "Actor"


class AsignacionAcumuladaResponseDTO(BaseModel):
    """Resultado de registrar un monto asignado acumulado para un Proveedor en la Emergencia."""

    emergencia_id: str
    proveedor_documento: str
    acumulado_proveedor_emergencia_cop: int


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
    consultas_legales: list[RegistroConsultaLegalDTO] = Field(default_factory=list)
    verificacion_legal_completada: bool = False
    verificacion_legal_limpia: bool = False
    bloqueo_duro_legal: bool = False
    antiguedad_rues_fecha: str | None = None
    politica_version_aplicada: str | None = None
    tope_individual_cop: int | None = None
    acumulado_proveedor_emergencia_cop: int = 0
    margen_individual_disponible_cop: int | None = None
    senales_riesgo_pendientes: list[str] = Field(default_factory=list)
    evidencia_experiencia_registrada: list[EvidenciaExperienciaAlternativaDTO] = Field(
        default_factory=list
    )
    bitacora_seqs: list[int] = Field(default_factory=list)
