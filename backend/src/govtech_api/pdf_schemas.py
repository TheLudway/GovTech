"""
Esquemas Pydantic para el procesamiento de facturas y OCR.
Define las estructuras de entrada y salida del endpoint de procesamiento de PDFs.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ==========================================
# ENTRADA: Solicitud de procesamiento de PDF
# ==========================================

class SolicitudProcesarPDF(BaseModel):
    """Solicitud para procesar un archivo PDF de factura."""
    
    # Archivo PDF en base64
    pdf_base64: str = Field(
        description="Archivo PDF codificado en base64",
    )


# ==========================================
# SALIDA: Datos OCR extraídos
# ==========================================

class DatosOCR(BaseModel):
    """Datos estructurados extraídos de la factura vía OCR."""
    
    nit_emisor: str = Field(
        description="NIT del emisor de la factura",
        example="800045276-1",
    )
    razon_social_emisor: str = Field(
        description="Razón social del emisor",
        example="AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA",
    )
    fecha_emision: str = Field(
        description="Fecha de emisión de la factura",
        example="10/02/2022",
    )
    monto_total: float = Field(
        description="Monto total de la factura en COP",
        example=8128180.0,
    )
    concepto_o_rubro: str = Field(
        description="Concepto o rubro de la factura",
        example="Licencia de software IDEA",
    )
    numero_factura: str = Field(
        description="Número de factura",
        example="FE 107",
    )
    cufe: str = Field(
        description="Código Único de Facturación Electrónica",
        example="NO_APLICABLE",
    )
    departamento: str = Field(
        description="Departamento",
        example="BOGOTA",
    )


# ==========================================
# SALIDA: Resultado de validación
# ==========================================

class ResultadoValidacion(BaseModel):
    """Resultado de la validación y auditoría de la factura."""
    
    decision_definitiva: Literal[
        "APROBADO", "NO_APROBADO", "SOLICITUD_COORDINADOR", "APROBADO_CON_TOPE"
    ] = Field(
        description="Decisión definitiva del sistema",
        example="APROBADO",
    )
    motivo_decision: str = Field(
        description="Motivo de la decisión",
        example="Compra validada: el proveedor pasó RUES, DIAN y los topes de SECOP.",
    )
    pode_contratar_automaticamente: bool = Field(
        description="Puede contratarse automáticamente",
        example=True,
    )
    requiere_revision_coordinador: bool = Field(
        description="Requiere revisión del coordinador",
        example=False,
    )
    bloqueo_duro_legal: bool = Field(
        description="Bloqueo legal detectado",
        example=False,
    )
    monto_aprobado_cop: float = Field(
        description="Monto aprobado en COP",
        example=700000000.0,
    )
    sobrecosto_pct: float = Field(
        description="Porcentaje de sobrecosto respecto a referencia",
        example=0.0,
    )
    observaciones: str = Field(
        description="Observaciones detalladas",
        example="Proveedor aprobado y habilitado.",
    )
    fuentes_consultadas: int = Field(
        description="Número de fuentes validadas (RUES, DIAN, SECOP)",
        example=3,
    )


# ==========================================
# SALIDA Completa del Endpoint
# ==========================================

class RespuestaProcesamientoPDF(BaseModel):
    """Respuesta completa del endpoint de procesamiento de facturas."""
    
    # Datos de entrada identificados
    datos_ocr: DatosOCR
    
    # Resultado de la validación
    resultado_validacion: ResultadoValidacion
    
    # Metadatos del procesamiento
    tiempo_procesamiento_segundos: Optional[float] = Field(
        default=None,
        description="Tiempo de procesamiento en segundos",
    )
    metodo_procesamiento: str = Field(
        default="ocr_groq_validacion",
        description="Método utilizado para el procesamiento",
    )
    fuentes_adicionales: Optional[list[str]] = Field(
        default=None,
        description="Lista de fuentes consultadas adicionalmente",
    )


# ==========================================
# MODELO DE RESUMEN PARA LISTADO
# ==========================================

class ResumenFacturaDTO(BaseModel):
    """Resumen simplificado para listados o respuestas resumidas."""
    
    nit: str = Field(
        description="NIT de la empresa",
        example="800045276-1",
    )
    empresa: str = Field(
        description="Razón social o nombre comercial",
        example="AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA",
    )
    concepto: str = Field(
        description="Concepto o rubro de la factura",
        example="Licencia de software IDEA",
    )
    monto_solicitado: float = Field(
        description="Monto solicitado en la factura",
        example=8128180.0,
    )
    monto_aprobado: float = Field(
        description="Monto aprobado por el sistema",
        example=700000000.0,
    )
    decision: str = Field(
        description="Decisión del sistema de validación",
        example="APROBADO",
    )
    departamento: str = Field(
        description="Departamento",
        example="BOGOTA",
    )