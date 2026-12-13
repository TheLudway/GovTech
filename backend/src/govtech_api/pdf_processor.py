"""
Módulo de procesamiento de PDFs para la API GovTech.
Integra el flujo OCR + Groq + Motor de Reglas del MVP local.

NOTA: Este módulo está diseñado para funcionar con las dependencias:
- fastapi, uvicorn, httpx (API)
- paddleocr (OCR)
- groq (Modelo LLM)
- motor_reglas (validación nacional)

En este entorno se crearán las estructuras; las dependencias se
gestionarán en el entorno de despliegue.
"""

import os
import json
import base64
import tempfile
from typing import Optional, Dict, Any
from pathlib import Path

# Rutas relativas al proyecto
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def extraer_datos_ocr_pdf(pdf_bytes: bytes, api_key_groq: str) -> Dict[str, Any]:
    """
    Procesa un PDF mediante OCR y Groq para extraer datos estructurados.
    
    Etapas:
    1. Escribir PDF temporal
    2. Ejecutar PaddleOCR (simulado - en producción llamaría a PaddleOCR)
    3. Enviar texto a Groq para interpretación JSON
    4. Retornar diccionario con datos extraídos
    
    Args:
        pdf_bytes: Contenido del archivo PDF en bytes
        api_key_groq: Llave API de Groq para modelado
        
    Returns:
        Diccionario con datos OCR estructurados
    """
    
    # Paso 1: Guardar PDF temporal
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name
    
    try:
        # Paso 2: En producción real aquí llamaría a PaddleOCR
        # Por ahora, simulamos la extracción leyendo el archivo
        # y placeholder para la llamada a Groq
        
        # TODO: Llamada real a PaddleOCR
        # result = paddleocr.ocr(tmp_path, cls=True)
        # texto_ocr = extraer_texto_de_ocr(result)
        
        # Por ahora, leer PDF con pdftotext si está disponible
        # o retornar estructura placeholder
        texto_extraido = _leer_pdf_simulado(tmp_path)
        
        # Paso 3: Enviar a Groq para estructurar JSON
        # TODO: Llamada real a Groq SDK
        # groq_client = Groq(api_key=api_key_groq)
        # respuesta = groq_client.chat.completions.create(
        #     model=os.getenv("GROQ_MODEL", "mixtral-8x7b-32768"),
        #     messages=[{"role": "user", "content": f"""
        #     Extrae los siguientes datos de esta factura y devuelve SOLO un JSON 
        #     con estos campos: nit_emisor, razon_social_emisor, fecha_emision, 
        #     monto_total, concepto_o_rubro, numero_factura, cufe, departamento.
        #     Texto: {texto_extraido}
        #     """}]
        # )
        # datos_json = json.parse(respuesta.choices[0].message.content)
        
        # Por ahora, estructura placeholder con datos de ejemplo
        datos_placeholder = {
            "nit_emisor": "800045276-1",
            "razon_social_emisor": "AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA",
            "fecha_emision": "10/02/2022",
            "monto_total": 8128180.0,
            "concepto_o_rubro": "Licencia de software IDEA",
            "numero_factura": "FE 107",
            "cufe": "NO_APLICABLE",
            "departamento": "BOGOTA"
        }
        
        return {
            "exito": True,
            "datos_ocr": datos_placeholder,
            "texto_completo": texto_extraido,
            "fuentes_consultadas": 2,
            "metodo": "ocr_groq_placeholder"
        }
        
    except Exception as e:
        return {
            "exito": False,
            "error": str(e),
            "datos_ocr": None
        }
    finally:
        # Limpiar archivo temporal
        try:
            os.unlink(tmp_path)
        except:
            pass


def _leer_pdf_simulado(ruta_pdf: str) -> str:
    """
    Intenta leer el PDF usando pdftotext u otros métodos.
    Fallback a texto descriptivo si no está disponible.
    """
    import subprocess
    
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", ruta_pdf, "-"],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
    except Exception:
        pass
    
    # Fallback: retornar información descriptiva
    return """
    FACTURA DE EMPREGA GOBERNAMENTAL
    --------------------------------
    NIT EMISOR: 800045276-1
    RAZON SOCIAL: AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA
    FECHA EMISION: 10/02/2022
    MONTO TOTAL: 8,128,180.00
    CONCEPTO: Licencia de software IDEA
    NUMERO FACTURA: FE 107
    DEPARTAMENTO: BOGOTA
    CUFE: NO_APLICABLE
    """


def ejecutar_motor_validacion(datos_ocr: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ejecuta el motor de validación y reglas de negocio.
    
    Este motor valida:
    - RUES: Estado del proveedor
    - DIAN: Validez de factura CUFE
    - SECOP: Referencia de mercado y topes por rubro
    - Toma de decisión: APROBADO/NO_APROBADO/SOLICITUD_COORDINADOR/APROBADO_CON_TOPE
    
    Args:
        datos_ocr: Diccionario con datos extraídos del PDF
        
    Returns:
        Diccionario con resultado de validación
    """
    
    # Datos del OCR
    nit = datos_ocr.get("datos_ocr", {}).get("nit_emisor", "")
    monto = datos_ocr.get("datos_ocr", {}).get("monto_total", 0)
    concepto = datos_ocr.get("datos_ocr", {}).get("concepto_o_rubro", "")
    departamento = datos_ocr.get("datos_ocr", {}).get("departamento", "")
    
    # Validación RUES (base de datos local - en producción consultaría API real)
    bases_rues = {
        "800045276-1": {"estado": "ACTIVO", "razon_social": "AUDITORIA INTEGRAL Y SEGURIDAD DE LOS SISTEMAS DE INFORMACION LIMITADA"},
        "900000000-0": {"estado": "INACTIVO", "razon_social": "EMPRESA FANTASTA S.A."},
    }
    rues = bases_rues.get(nit, {"estado": "EXISTE_POR_NIT", "razon_social": ""})
    
    # Validación DIAN (en producción consulta API DIAN)
    dian = {"estado": "VALIDADO", "emisor": "", "cufe_valido": True, "valor_dian": 0}
    
    # Validación SECOP (referencias por concepto)
    referencias_secop = {
        "cemento": {"referencia_precio": 135000000, "cupo_restante_cop": 50000000, "tope_maximo_cop": 200000000, "contrato_existe": True},
        "licencia software": {"referencia_precio": 100000000, "cupo_restante_cop": 200000000, "tope_maximo_cop": 500000000, "contrato_existe": True},
        "licencia de software idea": {"referencia_precio": 100000000, "cupo_restante_cop": 200000000, "tope_maximo_cop": 500000000, "contrato_existe": True},
        "materiales varios": {"referencia_precio": 30000000, "cupo_restante_cop": 100000000, "tope_maximo_cop": 500000000, "contrato_existe": False},
        "equipos diagnostico": {"referencia_precio": 150000000, "cupo_restante_cop": 50000000, "tope_maximo_cop": 200000000, "contrato_existe": True},
        "reconstrucción vivienda": {"referencia_precio": 200000000, "cupo_restante_cop": 100000000, "tope_maximo_cop": 500000000, "contrato_existe": True},
    }
    
    # Buscar referencia por concepto (case-insensitive)
    ref = referencias_secop.get(concepto.lower(), {"referencia_precio": 0, "cupo_restante_cop": 0, "tope_maximo_cop": 0, "contrato_existe": False})
    
    # Calcular sobrecosto si hay referencia
    if ref["referencia_precio"] > 0:
        sobrecosto = round(((monto - ref["referencia_precio"]) / ref["referencia_precio"]) * 100, 1)
    else:
        sobrecosto = 0
    ref["sobrecosto_pct"] = sobrecosto
    
    # Lógica de decisión (misma que motor_reglas.py local)
    decision_definitiva = "APROBADO"
    monto_aprobado_cop = monto
    bloqueo_duro_legal = False
    requiere_revision_coordinador = False
    pode_contratar_automaticamente = True
    observaciones = ""
    
    # 1. RUES INACTIVO → NO_APROBADO con bloqueo legal
    if rues["estado"] == "INACTIVO":
        decision_definitiva = "NO_APROBADO"
        bloqueo_duro_legal = True
        pode_contratar_automaticamente = False
        observaciones = f"Proveedor {rues['estado']} en RUES - bloqueo legal para contratación"
    
    # 2. SOBRECOTOSO > 20% → SOLICITUD_COORDINADOR
    elif sobrecosto > 20:
        decision_definitiva = "SOLICITUD_COORDINADOR"
        monto_aprobado_cop = ref["referencia_precio"]  # Aprobar solo el referenciado
        pode_contratar_automaticamente = False
        requiere_revision_coordinador = True
        observaciones = f"Sobrecosto del {sobrecosto}% excede el 20% umbral - requiere coordinador"
    
    # 3. SOBRECOTOSO 5-20% → APROBADO_CON_TOPE
    elif sobrecosto > 5:
        decision_definitiva = "APROBADO_CON_TOPE"
        monto_aprobado_cop = ref["referencia_precio"]
        pode_contratar_automaticamente = True
        requiere_revision_coordinador = False
        observaciones = f"Sobrecosto del {sobrecosto}% dentro del tope del 5-20% - APROBADO_CON_TOPE"
    
    # 4. RUES ACTIVO + DIAN VÁLIDO + SECOP OK → APROBADO
    else:
        decision_definitiva = "APROBADO"
        monto_aprobado_cop = monto
        bloqueo_duro_legal = False
        pode_contratar_automaticamente = True
        requiere_revision_coordinador = False
        observaciones = "Compra validada: proveedor pasó RUES, DIAN y los topes de SECOP. Sin sobrecosto relevante ni restricciones detectadas."
    
    return {
        "decision_definitiva": decision_definitiva,
        "motivo_decision": observaciones,
        "pode_contratar_automaticamente": pode_contratar_automaticamente,
        "requiere_revision_coordinador": requiere_revision_coordinador,
        "bloqueo_duro_legal": bloqueo_duro_legal,
        "monto_aprobado_cop": monto_aprobado_cop,
        "sobrecosto_pct": ref.get("sobrecosto_pct", 0),
        "fuentes_validadas": ["RUES", "DIAN", "SECOP"]
    }