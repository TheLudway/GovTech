from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EstadoFactura = Literal["VALIDADA", "PENDIENTE_VERIFICACION", "RECHAZADA_DIAN"]
ResultadoVerificacion = Literal["CONFIRMADO", "RECHAZADO", "PENDIENTE", "NO_APLICABLE"]
FuenteVerificacion = Literal["DIAN", "SECOP"]


class VerificacionExternaDTO(BaseModel):
    """Verificación Externa (ADR-0004): conserva método, fuente, fecha y resultado original."""

    fuente: FuenteVerificacion
    metodo: str
    fecha_consulta: str
    resultado: ResultadoVerificacion
    detalle: str


class CargarFacturaRequest(BaseModel):
    """Carga de una Factura sobre una Asignación existente."""

    asignacion_id: str = Field(min_length=3, max_length=50)
    cufe: str = Field(min_length=3, max_length=200, description="CUFE o 'NO_APLICABLE' si no es obligado a facturar")
    numero_factura: str = Field(min_length=1, max_length=100)
    nit_emisor: str = Field(min_length=3, max_length=50)
    monto: int = Field(gt=0)
    fecha_emision: str = Field(min_length=4, max_length=10)
    concepto: str = Field(min_length=3, max_length=300)
    cargado_por: str = Field(min_length=3, max_length=200)


class FacturaDTO(BaseModel):
    factura_id: str
    asignacion_id: str
    emergencia_id: str
    cufe: str
    numero_factura: str
    nit_emisor: str
    monto: int
    fecha_emision: str
    concepto: str
    estado: EstadoFactura
    verificacion_dian: VerificacionExternaDTO
    verificacion_secop: VerificacionExternaDTO
    cargado_por: str
    fecha_carga: str
    bitacora_seqs: list[int] = Field(default_factory=list)


class RegistrarConstanciaRequest(BaseModel):
    """Constancia de Recibido para una Asignación, total o parcial (Entrega Parcial)."""

    asignacion_id: str = Field(min_length=3, max_length=50)
    cantidad_entregada: str = Field(min_length=3, max_length=500)
    monto_recibido_cop: int = Field(gt=0, description="Valor en COP de lo certificado en esta Constancia")
    fecha_entrega: str = Field(min_length=4, max_length=10)
    estado_bienes: str = Field(min_length=3, max_length=300)
    municipio: str = Field(min_length=3, max_length=200)
    entrega_parcial: bool = False
    responsable_en_terreno: str = Field(min_length=3, max_length=200)
    aprobado_por_responsable_en_terreno: bool
    registrado_por: str = Field(min_length=3, max_length=200)


class ConstanciaRecibidoDTO(BaseModel):
    constancia_id: str
    asignacion_id: str
    emergencia_id: str
    cantidad_entregada: str
    monto_recibido_cop: int
    fecha_entrega: str
    estado_bienes: str
    municipio: str
    entrega_parcial: bool
    responsable_en_terreno: str
    registrado_por: str
    fecha_registro: str
    bitacora_seqs: list[int] = Field(default_factory=list)
