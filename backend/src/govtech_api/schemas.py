from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

NivelEmergencia = Literal["CONFIRMADO", "PROBABLE", "POR_CONFIRMAR"]
EstadoSobres = Literal["SOBRES_SELLADOS", "OFERTAS_ABIERTAS"]
VeredictoControlPrevio = Literal[
    "VALIDADO",
    "ALERTA_PREVENTIVA",
    "BLOQUEO_DURO",
    "PENDIENTE_REVISION_HUMANA",
]
EstadoFuentesBidder = Literal[
    "VERIFICADA",
    "PENDIENTE_FALLA_FUENTE",
    "SIN_DOCUMENTO_TRIBUTARIO",
    "NO_CONSULTADA",
]


class RubroSugeridoDTO(BaseModel):
    id: str
    nombre: str


class ClasificacionEmergenciaDTO(BaseModel):
    nivel: NivelEmergencia
    puntaje: int
    metodo: Literal["HEURISTICA_NORMATIVA_Y_TEXTO"]
    rubro_sugerido: RubroSugeridoDTO
    evidencias: list[str]


class EntidadCompradoraDTO(BaseModel):
    nombre: str
    nit: str | None
    departamento: str | None
    municipio: str | None


class BiddersResumenFilaDTO(BaseModel):
    estado_sobres: EstadoSobres
    proveedores_respondientes_reportados: int


class ProcesoEmergenciaItemDTO(BaseModel):
    id: str
    plataforma: str
    notice_uid: str | None
    referencia: str | None
    url_secop: str | None
    entidad: EntidadCompradoraDTO
    objeto: str
    descripcion: str | None
    modalidad: str | None
    justificacion_modalidad: str | None
    unspsc_code: str | None
    valor_base_cop: int
    estado_proceso: str | None
    estado_apertura: str | None
    adjudicado: bool
    fecha_publicacion: str | None
    fecha_cierre_ofertas: str | None
    clasificacion_emergencia: ClasificacionEmergenciaDTO
    bidders_resumen: BiddersResumenFilaDTO


class ResumenListadoEmergenciaDTO(BaseModel):
    total_procesos: int
    monto_estimado_total_cop: int
    confirmados: int
    probables: int
    por_confirmar: int


class ListadoProcesosEmergenciaResponse(BaseModel):
    as_of: str | None
    resumen: ResumenListadoEmergenciaDTO
    items: list[ProcesoEmergenciaItemDTO]


class VerificacionFuenteDTO(BaseModel):
    """Registro de una Verificación Externa individual (ADR-0004: método, fuente, fecha y resultado original)."""

    fuente: Literal["RUES", "SECOP_PERFIL", "SECOP_SANCIONES", "PEP"]
    metodo: Literal["CROMA_API"]
    endpoint: str
    documento_consultado: str
    fecha_consulta: str
    fecha_dato_fuente: str | None
    resultado: Literal["CONSULTADA", "NO_ENCONTRADO", "FALLA_FUENTE"]
    detalle: str | None


class ControlPrevioBidderDTO(BaseModel):
    veredicto: VeredictoControlPrevio
    estado_fuentes: EstadoFuentesBidder
    estado_matricula_rues: str | None = None
    fecha_constitucion_rues: str | None = None
    creada_post_sismo: bool = False
    ciiu_principal: str | None = None
    ciiu_coherente_con_rubro: bool | None = None
    contratos_previos_secop: int | None = None
    sanciones_secop: int | None = None
    es_pep_o_vinculado: bool | None = None
    alertas: list[str]
    verificaciones: list[VerificacionFuenteDTO] = []


class BidderEnriquecidoDTO(BaseModel):
    id: str
    process_id: str
    plataforma: str
    razon_social: str
    documento_nit: str | None
    tipo_documento: str | None
    puntaje_oferta: str | None
    adjudicado: bool | None
    numero_contrato: str | None
    fecha_publicacion: str | None
    control_previo: ControlPrevioBidderDTO


class DetalleProcesoBiddersResponse(BaseModel):
    as_of: str | None
    proceso: ProcesoEmergenciaItemDTO
    estado_sobres: EstadoSobres
    mensaje_sobres: str | None
    bidders_total: int
    bidders_con_alertas: int
    bidders: list[BidderEnriquecidoDTO]

