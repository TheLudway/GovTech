from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query

from govtech_api.actores import ActorRepository, ActorService
from govtech_api.actores_routes import create_actores_router
from govtech_api.asignaciones import AsignacionRepository, AsignacionService
from govtech_api.asignaciones_routes import create_asignaciones_router
from govtech_api.bidders_enrichment import obtener_detalle_proceso_y_bidders
from govtech_api.bitacora import BitacoraAuditable
from govtech_api.bitacora_routes import create_bitacora_router
from govtech_api.classifier import FECHA_SISMO, construir_listado_con_polars
from govtech_api.croma_gateway import CromaGateway, CromaUpstreamError, HttpCromaGateway
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_routes import create_control_previo_router
from govtech_api.cuadre import CuadreService, ExcepcionCuadreRepository
from govtech_api.cuadre_routes import create_cuadre_router
from govtech_api.factura_verificacion import FacturaVerificacionGateway, SimuladaFacturaVerificacionGateway
from govtech_api.facturas import FacturaRepository, FacturaService
from govtech_api.facturas_routes import create_facturas_router
from govtech_api.pdf_processor import extraer_datos_ocr_pdf, ejecutar_motor_validacion
from govtech_api.pdf_schemas import (
    SolicitudProcesarPDF,
    DatosOCR,
    ResultadoValidacion,
    RespuestaProcesamientoPDF,
)
from govtech_api.rubros import RubroRepository, RubroService
from govtech_api.rubros_routes import create_rubros_router
from govtech_api.schemas import (
    ListadoProcesosEmergenciaResponse,
    DetalleProcesoBiddersResponse,
    NivelEmergencia,
)

CONSULTAS_SEMILLA_EMERGENCIA: tuple[str, ...] = (
    "sismo",
    "urgencia manifiesta",
    "calamidad riesgo desastre",
)


def create_app(
    croma_gateway: CromaGateway | None = None,
    today: date | None = None,
    bitacora: BitacoraAuditable | None = None,
    ahora: Callable[[], datetime] | None = None,
    actor_db_path: str | None = None,
    rubro_db_path: str | None = None,
    asignacion_db_path: str | None = None,
    factura_db_path: str | None = None,
    factura_verificacion_gateway: FacturaVerificacionGateway | None = None,
    cuadre_db_path: str | None = None,
) -> FastAPI:
    # Una sola Bitácora Auditable por aplicación: la comparten Control Previo y el resto de módulos.
    bitacora_unica = bitacora if bitacora is not None else BitacoraAuditable()
    reloj: Callable[[], datetime] = ahora or (lambda: datetime.now(UTC))
    gateway_holder: dict[str, CromaGateway] = {}
    if croma_gateway is not None:
        gateway_holder["instance"] = croma_gateway

    get_today: Callable[[], date] = (lambda: today) if today is not None else date.today

    def resolve_gateway() -> CromaGateway:
        if "instance" not in gateway_holder:
            gateway_holder["instance"] = HttpCromaGateway()
        return gateway_holder["instance"]

    application = FastAPI(
        title="GovTech — Gasto de la Emergencia con Control Previo (API CROMA)",
        description=(
            "Backend sin base de datos que consume directamente la API de CROMA "
            "para clasificar procesos de contratación de la Emergencia con Polars "
            "y cruzar en relación 1:N cada proceso con sus bidders y control previo."
        ),
        version="0.1.0",
    )

    @application.get(
        "/api/emergencia/procesos",
        response_model=ListadoProcesosEmergenciaResponse,
        tags=["Emergencia · Procesos y Bidders"],
        summary="1. Listar y clasificar procesos de la Emergencia desde CROMA",
    )
    async def listar_procesos_emergencia(
        busqueda: Annotated[
            str | None,
            Query(
                description=(
                    "Texto libre opcional para consultar en CROMA. Si se omite, "
                    "ejecuta en paralelo las consultas semilla de emergencia."
                ),
                openapi_examples={
                    "por_defecto_emergencia": {
                        "summary": "Barrido automático de emergencia (por defecto)",
                        "value": None,
                    },
                    "sismo": {"summary": "Procesos que mencionan sismo", "value": "sismo"},
                    "urgencia_manifiesta": {
                        "summary": "Procesos por urgencia manifiesta",
                        "value": "urgencia manifiesta",
                    },
                },
            ),
        ] = None,
        nivel: Annotated[
            NivelEmergencia | None,
            Query(description="Filtrar por nivel clasificado (CONFIRMADO, PROBABLE, POR_CONFIRMAR)"),
        ] = None,
        rubro_id: Annotated[
            str | None,
            Query(
                description="Filtrar por Rubro PAE sugerido (ej. RUB-AGUA, RUB-ALOJ, RUB-SALUD, RUB-ALIM, RUB-PREV)"
            ),
        ] = None,
        departamento: Annotated[
            str | None,
            Query(description="Filtrar por departamento (ej. Chocó, Caldas, Tolima, Santander)"),
        ] = None,
        estado_proceso: Annotated[
            str | None,
            Query(description="Filtrar por estado en SECOP (ej. Evaluación, Publicado, Celebrado)"),
        ] = None,
        solo_activos: Annotated[
            bool,
            Query(description="Si es true, excluye procesos en Borrador, Cancelado, Terminado o Liquidado"),
        ] = True,
        limit: Annotated[
            int,
            Query(ge=1, le=100, description="Máximo de procesos a devolver"),
        ] = 30,
    ) -> ListadoProcesosEmergenciaResponse:
        gw = resolve_gateway()
        terminos = (busqueda.strip(),) if busqueda and busqueda.strip() else CONSULTAS_SEMILLA_EMERGENCIA

        try:
            respuestas = await asyncio.gather(
                *(
                    gw.search_processes(
                        query=termino,
                        from_date=FECHA_SISMO,
                        department=departamento or "",
                        status=estado_proceso or "",
                        per_page=40,
                    )
                    for termino in terminos
                )
            )
        except CromaUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        as_of: str | None = None
        raw_rows = []
        for data in respuestas:
            if as_of is None and isinstance(data.get("as_of"), str):
                as_of = data["as_of"]
            results = data.get("results")
            if isinstance(results, list):
                raw_rows.extend(results)

        return construir_listado_con_polars(
            raw_rows,
            as_of=as_of,
            today=get_today(),
            solo_activos=solo_activos,
            nivel_filtro=nivel,
            rubro_id_filtro=rubro_id,
            departamento_filtro=departamento,
            estado_proceso_filtro=estado_proceso,
            limit=limit,
        )

    @application.get(
        "/api/emergencia/procesos/{proceso_id}",
        response_model=DetalleProcesoBiddersResponse,
        tags=["Emergencia · Procesos y Bidders"],
        summary="2. Detalle 1:N de un proceso con todos sus bidders y control previo en vivo",
    )
    async def detalle_proceso_con_bidders(
        proceso_id: Annotated[
            str,
            Path(
                description=(
                    "Identificador del proceso devuelto por CROMA (`<platform>:<process_id>`, "
                    "por ejemplo `secop_ii:CO1.REQ.11392754`)."
                ),
                openapi_examples={
                    "emergencia_mogotes_4_bidders": {
                        "summary": "Gestión del riesgo / emergencias en Evaluación (1 -> 4 bidders)",
                        "description": "Compra de dron para evaluación de amenazas y emergencias en Mogotes con 4 proponentes reales.",
                        "value": "secop_ii:CO1.REQ.11392754",
                    },
                    "manizales_licitacion_6_bidders": {
                        "summary": "Licitación pública en Evaluación en Caldas (1 -> 6 bidders)",
                        "description": "Proceso activo en Evaluación con 6 proponentes reales para probar cruce 1:N.",
                        "value": "secop_ii:CO1.REQ.11312845",
                    },
                    "bolivar_sobres_sellados": {
                        "summary": "Licitación en Publicado con sobres sellados (1 -> 0 bidders)",
                        "description": "Convocatoria abierta cuyo bid_deadline aún no vence (demuestra SOBRES_SELLADOS).",
                        "value": "secop_ii:CO1.REQ.11490150",
                    },
                },
            ),
        ],
        enriquecer_bidders: Annotated[
            bool,
            Query(description="Cruza cada bidder contra SECOP, sanciones, PEP y RUES en CROMA"),
        ] = True,
        incluir_rues_live: Annotated[
            bool,
            Query(description="Consulta RUES en vivo por NIT para validar fecha de constitución post-sismo y CIIU"),
        ] = True,
    ) -> DetalleProcesoBiddersResponse:
        gw = resolve_gateway()
        try:
            detalle = await obtener_detalle_proceso_y_bidders(
                proceso_id,
                gateway=gw,
                today=get_today(),
                enriquecer_bidders=enriquecer_bidders,
                incluir_rues_live=incluir_rues_live,
            )
        except CromaUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        if detalle is None:
            raise HTTPException(
                status_code=404,
                detail=f"Proceso '{proceso_id}' no encontrado en CROMA SECOP.",
            )
        return detalle

    # NUEVO ENDPOINT: Procesamiento de factura PDF
    @application.post(
        "/api/factura/procesar",
        tags=["Factura · Procesamiento y Auditoría"],
        summary="Procesar factura PDF con OCR, validación y motor de reglas",
    )
    async def procesar_factura_pdf(
        request: dict,
    ) -> RespuestaProcesamientoPDF:
        """Procesa una factura PDF mediante OCR, validación y motor de reglas."""
        import json
        import time
        from fastapi import HTTPException

        inicio_tiempo = time.time()

        # 1. Obtener datos del cuerpo de la petición
        try:
            data = json.loads(json.dumps(request)) if isinstance(request, str) else request
            pdf_base64 = data.get("pdf_base64", "")
        except Exception:
            raise HTTPException(status_code=400, detail="Cuerpo JSON inválido")

        # 2. Verificar que sea un PDF Base64
        if not pdf_base64:
            raise HTTPException(
                status_code=400,
                detail="Falta el parámetro pdf_base64",
            )

        # 3. Decodificar PDF
        import base64
        try:
            pdf_bytes = base64.b64decode(pdf_base64)
        except Exception:
            raise HTTPException(status_code=400, detail="PDF Base64 inválido")

        if not pdf_bytes or len(pdf_bytes) == 0:
            raise HTTPException(status_code=400, detail="PDF vacío")

        # 4. Ejecutar extracción OCR + Groq
        try:
            groq_api_key = request.get("groq_api_key", "") if isinstance(request, dict) else ""
            ocr_resultado = extraer_datos_ocr_pdf(pdf_bytes, groq_api_key)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error durante el procesamiento OCR: {str(e)}",
            )

        if not ocr_resultado.get("exito", False):
            raise HTTPException(
                status_code=500,
                detail=f"Error en la extracción OCR: {ocr_resultado.get('error', 'unknown error')}",
            )

        datos_ocr = ocr_resultado.get("datos_ocr", {})

        # 5. Ejecutar motor de validación y reglas de negocio
        try:
            resultado_validacion = ejecutar_motor_validacion({
                "datos_ocr": datos_ocr,
            })
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error al ejecutar el motor de validación: {str(e)}",
            )

        # 6. Construir respuesta final
        tiempo_procesamiento = time.time() - inicio_tiempo

        # Mapear datos OCR al esquema de salida
        datos_ocr_schema = DatosOCR(
            nit_emisor=datos_ocr.get("nit_emisor", ""),
            razon_social_emisor=datos_ocr.get("razon_social_emisor", ""),
            fecha_emision=datos_ocr.get("fecha_emision", ""),
            monto_total=datos_ocr.get("monto_total", 0.0),
            concepto_o_rubro=datos_ocr.get("concepto_o_rubro", ""),
            numero_factura=datos_ocr.get("numero_factura", ""),
            cufe=datos_ocr.get("cufe", "NO_APLICABLE"),
            departamento=datos_ocr.get("departamento", ""),
        )

        # Construir respuesta completa
        respuesta = RespuestaProcesamientoPDF(
            datos_ocr=datos_ocr_schema,
            resultado_validacion=ResultadoValidacion(
                decision_definitiva=resultado_validacion.get("decision_definitiva", "APROBADO"),
                motivo_decision=resultado_validacion.get("motivo_decision", ""),
                pode_contratar_automaticamente=resultado_validacion.get("pode_contratar_automaticamente", True),
                requiere_revision_coordinador=resultado_validacion.get("requiere_revision_coordinador", False),
                bloqueo_duro_legal=resultado_validacion.get("bloqueo_duro_legal", False),
                monto_aprobado_cop=resultado_validacion.get("monto_aprobado_cop", 0),
                sobrecosto_pct=resultado_validacion.get("sobrecosto_pct", 0.0),
                observaciones=resultado_validacion.get("observaciones", ""),
                fuentes_consultadas=resultado_validacion.get("fuentes_validadas", []).__len__(),
            ),
            tiempo_procesamiento_segundos=round(tiempo_procesamiento, 2),
            metodo_procesamiento="ocr_groq_validacion_pipeline",
        )

        return respuesta

    # Actores y Compromiso Presupuestal: persistencia real en SQLite, no en memoria del proceso.
    # El parámetro por defecto (":memory:") mantiene aislados los tests; el entrypoint de
    # producción al final de este módulo pasa una ruta de archivo real.
    actor_repo = ActorRepository.conectar(actor_db_path or ":memory:")
    actor_service_holder: dict[str, ActorService] = {}

    def resolve_actor_service() -> ActorService:
        if "instance" not in actor_service_holder:
            actor_service_holder["instance"] = ActorService(
                repo=actor_repo,
                today=get_today,
                bitacora=bitacora_unica,
            )
        return actor_service_holder["instance"]

    application.include_router(create_actores_router(resolve_actor_service))

    # Rubros y Topes: su Tope depende en vivo de la Bolsa Total de Actores (#24), no de un valor
    # simulado. Misma persistencia real en SQLite que Actores, no en memoria ni en el navegador.
    rubro_repo = RubroRepository.conectar(rubro_db_path or ":memory:")
    rubro_service_holder: dict[str, RubroService] = {}

    def resolve_rubro_service() -> RubroService:
        if "instance" not in rubro_service_holder:
            rubro_service_holder["instance"] = RubroService(
                repo=rubro_repo,
                obtener_bolsa_total=lambda emergencia_id: resolve_actor_service()
                .obtener_bolsa_total(emergencia_id)
                .bolsa_total_cop,
                today=get_today,
                bitacora=bitacora_unica,
            )
        return rubro_service_holder["instance"]

    application.include_router(create_rubros_router(resolve_rubro_service))

    # Control previo existente
    service_holder: dict[str, ControlPrevioService] = {}

    def resolve_control_previo_service() -> ControlPrevioService:
        if "instance" not in service_holder:
            service_holder["instance"] = ControlPrevioService(
                croma_gateway=resolve_gateway(),
                today=get_today,
                bitacora=bitacora_unica,
            )
        return service_holder["instance"]

    # Agregar router de control previo
    application.include_router(create_control_previo_router(resolve_control_previo_service))

    # Asignación con cupo: depende de Actores (Saldo), Rubros (Cupo) y Control Previo (Validación y
    # Tope Individual), ya resueltos arriba. Misma persistencia real en SQLite que los anteriores.
    asignacion_repo = AsignacionRepository.conectar(asignacion_db_path or ":memory:")
    asignacion_service_holder: dict[str, AsignacionService] = {}

    def resolve_asignacion_service() -> AsignacionService:
        if "instance" not in asignacion_service_holder:
            asignacion_service_holder["instance"] = AsignacionService(
                repo=asignacion_repo,
                resolve_actor_service=resolve_actor_service,
                resolve_rubro_service=resolve_rubro_service,
                resolve_control_previo_service=resolve_control_previo_service,
                today=get_today,
                bitacora=bitacora_unica,
            )
        return asignacion_service_holder["instance"]

    application.include_router(create_asignaciones_router(resolve_asignacion_service))

    # Factura, Recibido y Duplicados: depende de Asignaciones (debe existir y estar APROBADA).
    # DIAN/SECOP se simulan (ADR-0004); el gateway es inyectable para pruebas con un Fake.
    factura_repo = FacturaRepository.conectar(factura_db_path or ":memory:")
    factura_gateway = factura_verificacion_gateway or SimuladaFacturaVerificacionGateway()
    factura_service_holder: dict[str, FacturaService] = {}

    def resolve_factura_service() -> FacturaService:
        if "instance" not in factura_service_holder:
            factura_service_holder["instance"] = FacturaService(
                repo=factura_repo,
                resolve_asignacion_service=resolve_asignacion_service,
                gateway=factura_gateway,
                today=get_today,
                bitacora=bitacora_unica,
            )
        return factura_service_holder["instance"]

    application.include_router(create_facturas_router(resolve_factura_service))

    # Cuadre Permanente: depende de Asignaciones, Rubros y Facturas, ya resueltos arriba. No
    # persiste el cuadre en sí (se recalcula en vivo, igual que el Tope de un Rubro); solo persiste
    # las excepciones a Alertas Preventivas.
    excepcion_cuadre_repo = ExcepcionCuadreRepository.conectar(cuadre_db_path or ":memory:")
    cuadre_service_holder: dict[str, CuadreService] = {}

    def resolve_cuadre_service() -> CuadreService:
        if "instance" not in cuadre_service_holder:
            cuadre_service_holder["instance"] = CuadreService(
                excepcion_repo=excepcion_cuadre_repo,
                resolve_asignacion_service=resolve_asignacion_service,
                resolve_rubro_service=resolve_rubro_service,
                resolve_factura_service=resolve_factura_service,
                today=get_today,
                bitacora=bitacora_unica,
            )
        return cuadre_service_holder["instance"]

    application.include_router(create_cuadre_router(resolve_cuadre_service))

    # Bitácora unificada: lectura filtrable con integridad y anexado para el resto de módulos
    application.include_router(
        create_bitacora_router(
            lambda: bitacora_unica,
            lambda: reloj().isoformat(timespec="seconds"),
        )
    )

    return application


app = create_app(
    actor_db_path="data/actores.db",
    rubro_db_path="data/rubros.db",
    asignacion_db_path="data/asignaciones.db",
    factura_db_path="data/facturas.db",
    cuadre_db_path="data/cuadre.db",
)