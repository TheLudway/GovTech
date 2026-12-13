from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

import polars as pl

from govtech_api.classifier import (
    FECHA_SISMO,
    clean_entity_name,
    determinar_estado_sobres,
    evaluar_proceso_emergencia,
)
from govtech_api.croma_gateway import CromaGateway, CromaUpstreamError
from govtech_api.schemas import (
    BidderEnriquecidoDTO,
    BiddersResumenFilaDTO,
    ClasificacionEmergenciaDTO,
    ControlPrevioBidderDTO,
    DetalleProcesoBiddersResponse,
    EntidadCompradoraDTO,
    EstadoFuentesBidder,
    NivelEmergencia,
    ProcesoEmergenciaItemDTO,
    VeredictoControlPrevio,
    VerificacionFuenteDTO,
)

ENDPOINT_RUES = "/co/rues/entity-by-nit/v1"
ENDPOINT_SECOP_PERFIL = "/co/secop/profile/v1"
ENDPOINT_SECOP_SANCIONES = "/co/secop/sanctions-search/v1"
ENDPOINT_PEP = "/co/funcion-publica-pep/person/v1"

DIVISIONES_CIIU_POR_RUBRO: dict[str, frozenset[str]] = {
    "RUB-AGUA": frozenset({"22", "25", "28", "36", "37", "38", "39", "42", "43", "46", "49", "71"}),
    "RUB-ALOJ": frozenset({"13", "16", "23", "25", "41", "42", "43", "46", "55", "71"}),
    "RUB-SALUD": frozenset({"21", "32", "46", "47", "86", "87", "88"}),
    "RUB-ALIM": frozenset({"01", "10", "11", "46", "47", "49", "56", "88"}),
    "RUB-PREV": frozenset({"26", "27", "28", "42", "46", "61", "62", "63", "71", "72", "84"}),
}


def extraer_codigo_ciiu(raw_activity: Any) -> str | None:
    if not raw_activity:
        return None
    match = re.search(r"(\d{4})", str(raw_activity))
    return match.group(1) if match else None


def evaluar_coherencia_ciiu(rubro_id: str, codigos_ciiu: list[str]) -> bool | None:
    if not codigos_ciiu:
        return None
    divisiones_validas = DIVISIONES_CIIU_POR_RUBRO.get(rubro_id)
    if divisiones_validas is None:
        return True
    return any(codigo[:2] in divisiones_validas for codigo in codigos_ciiu)


def normalizar_bidders_con_polars(
    raw_bidders: list[dict[str, Any]],
    fallback_process_id: str,
) -> list[dict[str, Any]]:
    if not raw_bidders:
        return []

    filas: list[dict[str, Any]] = []
    for idx, b in enumerate(raw_bidders):
        bidder_id = str(b.get("id") or f"{fallback_process_id}:row-{idx}")
        doc_raw = b.get("bidder_document")
        doc = re.sub(r"\D", "", str(doc_raw)) if doc_raw else None
        filas.append(
            {
                "id": bidder_id,
                "process_id": str(b.get("process_id") or fallback_process_id),
                "plataforma": str(b.get("platform") or "secop_ii"),
                "razon_social": clean_entity_name(str(b.get("bidder") or "Proponente sin nombre")),
                "documento_nit": doc or None,
                "tipo_documento": str(b["bidder_document_type"]) if b.get("bidder_document_type") else None,
                "puntaje_oferta": str(b["score"]) if b.get("score") is not None else None,
                "adjudicado": bool(b["awarded"]) if isinstance(b.get("awarded"), bool) else None,
                "numero_contrato": str(b["contract_number"]) if b.get("contract_number") else None,
                "fecha_publicacion": str(b["published_date"]) if b.get("published_date") else None,
            }
        )

    df = (
        pl.DataFrame(filas)
        .unique(subset=["id"], maintain_order=True)
        .sort("razon_social")
    )
    return df.to_dicts()


async def _enriquecer_un_bidder(
    bidder_row: dict[str, Any],
    *,
    rubro_id: str,
    gateway: CromaGateway,
    enriquecer: bool,
    incluir_rues_live: bool,
    today: date,
) -> BidderEnriquecidoDTO:
    doc = bidder_row["documento_nit"]
    if not enriquecer:
        return BidderEnriquecidoDTO(
            **bidder_row,
            control_previo=ControlPrevioBidderDTO(
                veredicto="PENDIENTE_REVISION_HUMANA",
                estado_fuentes="NO_CONSULTADA",
                estado_matricula_rues=None,
                fecha_constitucion_rues=None,
                creada_post_sismo=False,
                ciiu_principal=None,
                ciiu_coherente_con_rubro=None,
                contratos_previos_secop=None,
                sanciones_secop=None,
                es_pep_o_vinculado=None,
                alertas=["Enriquecimiento de control previo desactivado en la consulta."],
            ),
        )

    if not doc:
        return BidderEnriquecidoDTO(
            **bidder_row,
            control_previo=ControlPrevioBidderDTO(
                veredicto="PENDIENTE_REVISION_HUMANA",
                estado_fuentes="SIN_DOCUMENTO_TRIBUTARIO",
                estado_matricula_rues=None,
                fecha_constitucion_rues=None,
                creada_post_sismo=False,
                ciiu_principal=None,
                ciiu_coherente_con_rubro=None,
                contratos_previos_secop=None,
                sanciones_secop=None,
                es_pep_o_vinculado=None,
                alertas=[
                    "Proponente plural (consorcio / unión temporal) sin NIT propio publicado en SECOP: requiere Revisión Humana de integrantes."
                ],
            ),
        )

    alertas: list[str] = []
    verificaciones: list[VerificacionFuenteDTO] = []
    fallo_fuente = False
    requiere_revision = False
    regimen_aplicable_determinado = False
    fecha_consulta = today.isoformat()

    # Consultas en paralelo sobre fuentes oficiales vía CROMA
    tareas: dict[str, Any] = {
        "secop_profile": gateway.get_secop_profile(doc),
        "secop_sanctions": gateway.search_secop_sanctions(doc),
    }
    if incluir_rues_live:
        tareas["rues"] = gateway.get_rues_entity_by_nit(doc)

    claves = list(tareas.keys())
    resultados = await asyncio.gather(*(tareas[k] for k in claves), return_exceptions=True)
    mapa_res: dict[str, Any] = dict(zip(claves, resultados, strict=True))

    estado_matricula: str | None = None
    fecha_constitucion: str | None = None
    creada_post_sismo = False
    ciiu_principal: str | None = None
    codigos_ciiu: list[str] = []
    documentos_pep_a_consultar: list[str] = []
    rues_matched = False
    rues_respuesta_ambigua = False

    if incluir_rues_live:
        res_rues = mapa_res["rues"]
        if isinstance(res_rues, BaseException):
            fallo_fuente = True
            alertas.append("Falla de fuente externa RUES (ADR-0004); requiere revisión humana.")
            verificaciones.append(
                VerificacionFuenteDTO(
                    fuente="RUES",
                    metodo="CROMA_API",
                    endpoint=ENDPOINT_RUES,
                    documento_consultado=doc,
                    fecha_consulta=fecha_consulta,
                    fecha_dato_fuente=None,
                    resultado="FALLA_FUENTE",
                    detalle=None,
                )
            )
        elif not isinstance(res_rues, dict) or not isinstance(res_rues.get("found"), bool):
            fallo_fuente = True
            alertas.append("Respuesta RUES incompleta o ambigua; requiere revisión humana.")
            verificaciones.append(
                VerificacionFuenteDTO(
                    fuente="RUES",
                    metodo="CROMA_API",
                    endpoint=ENDPOINT_RUES,
                    documento_consultado=doc,
                    fecha_consulta=fecha_consulta,
                    fecha_dato_fuente=None,
                    resultado="FALLA_FUENTE",
                    detalle=None,
                )
            )
        else:
            encontrado = (
                res_rues["found"] and isinstance(res_rues.get("entity"), dict)
            )
            if res_rues["found"] and not encontrado:
                fallo_fuente = True
                rues_respuesta_ambigua = True
                alertas.append("Respuesta RUES incompleta o ambigua; requiere revisión humana.")
            if encontrado:
                rues_matched = True
                ent = res_rues["entity"]
                estado_raw = ent.get("registration_status")
                if not isinstance(estado_raw, str) or not estado_raw.strip():
                    fallo_fuente = True
                    rues_respuesta_ambigua = True
                    alertas.append("Estado de matrícula RUES ausente o ambiguo; requiere revisión humana.")
                estado_matricula = (
                    estado_raw.strip().upper() if isinstance(estado_raw, str) and estado_raw.strip() else None
                )
                fecha_constitucion = str(ent.get("registration_date") or "") or None
                if estado_matricula == "ACTIVA":
                    alertas.append(
                        "RUES reporta matrícula ACTIVA; esto no acredita renovación vigente. "
                        "Confirmar si la renovación aplica según el régimen de esta operación."
                    )
                if fecha_constitucion and fecha_constitucion >= FECHA_SISMO:
                    requiere_revision = True
                    creada_post_sismo = True
                    alertas.append(
                        f"Proveedor constituido después del sismo ({fecha_constitucion} >= {FECHA_SISMO})."
                    )
                if estado_matricula and estado_matricula != "ACTIVA":
                    requiere_revision = True
                    alertas.append(
                        f"Estado de matrícula RUES {estado_matricula}: requiere confirmación legal; no es bloqueo automático."
                    )

                for campo in ("primary_activity", "secondary_activity", "ciiu_3", "ciiu_4"):
                    cod = extraer_codigo_ciiu(ent.get(campo))
                    if cod and cod not in codigos_ciiu:
                        codigos_ciiu.append(cod)
                ciiu_principal = codigos_ciiu[0] if codigos_ciiu else None

                parties = ent.get("related_parties")
                if isinstance(parties, list):
                    for party in parties[:3]:
                        if isinstance(party, dict) and party.get("document_number"):
                            rep_doc = re.sub(r"\D", "", str(party["document_number"]))
                            if rep_doc and rep_doc not in documentos_pep_a_consultar:
                                documentos_pep_a_consultar.append(rep_doc)
            else:
                alertas.append("Sin coincidencia en RUES por NIT: requiere Revisión Humana.")
            verificaciones.append(
                VerificacionFuenteDTO(
                    fuente="RUES",
                    metodo="CROMA_API",
                    endpoint=ENDPOINT_RUES,
                    documento_consultado=doc,
                    fecha_consulta=fecha_consulta,
                    fecha_dato_fuente=fecha_constitucion,
                    resultado=(
                        "FALLA_FUENTE"
                        if rues_respuesta_ambigua
                        else "CONSULTADA"
                        if encontrado
                        else "NO_ENCONTRADO"
                    ),
                    detalle=None,
                )
            )

    if not documentos_pep_a_consultar:
        documentos_pep_a_consultar.append(doc)

    ciiu_coherente = evaluar_coherencia_ciiu(rubro_id, codigos_ciiu)
    if ciiu_coherente is False and ciiu_principal:
        requiere_revision = True
        alertas.append(
            f"Actividad económica CIIU {ciiu_principal} no guarda coherencia con el Rubro {rubro_id}."
        )

    contratos_previos: int | None = None
    res_prof = mapa_res["secop_profile"]
    if isinstance(res_prof, BaseException):
        fallo_fuente = True
        alertas.append("Falla de fuente externa SECOP Profile (ADR-0004); requiere revisión humana.")
        verificaciones.append(
            VerificacionFuenteDTO(
                fuente="SECOP_PERFIL",
                metodo="CROMA_API",
                endpoint=ENDPOINT_SECOP_PERFIL,
                documento_consultado=doc,
                fecha_consulta=fecha_consulta,
                fecha_dato_fuente=None,
                resultado="FALLA_FUENTE",
                detalle=None,
            )
        )
    else:
        profile_found = isinstance(res_prof, dict) and isinstance(res_prof.get("found"), bool)
        as_contractor = res_prof.get("as_contractor") if isinstance(res_prof, dict) else None
        contract_count = as_contractor.get("contracts") if isinstance(as_contractor, dict) else None
        profile_valid = profile_found and (
            res_prof["found"] is False
            or (
                isinstance(contract_count, int)
                and not isinstance(contract_count, bool)
                and contract_count >= 0
            )
        )
        if profile_valid:
            contratos_previos = contract_count if res_prof["found"] else 0
            if contratos_previos == 0:
                alertas.append(
                    "SECOP no muestra contratos previos; no prueba ausencia de experiencia. "
                    "Puede acreditarse experiencia alternativa y requiere verificación."
                )
        else:
            fallo_fuente = True
            alertas.append("Respuesta SECOP Profile incompleta o ambigua; requiere revisión humana.")
        verificaciones.append(
            VerificacionFuenteDTO(
                fuente="SECOP_PERFIL",
                metodo="CROMA_API",
                endpoint=ENDPOINT_SECOP_PERFIL,
                documento_consultado=doc,
                fecha_consulta=fecha_consulta,
                fecha_dato_fuente=None,
                resultado="CONSULTADA" if profile_valid else "FALLA_FUENTE",
                detalle=None,
            )
        )

    sanciones_total: int | None = None
    res_sanc = mapa_res["secop_sanctions"]
    if isinstance(res_sanc, BaseException):
        fallo_fuente = True
        alertas.append("Falla de fuente externa SECOP Sanciones (ADR-0004); requiere revisión humana.")
        verificaciones.append(
            VerificacionFuenteDTO(
                fuente="SECOP_SANCIONES",
                metodo="CROMA_API",
                endpoint=ENDPOINT_SECOP_SANCIONES,
                documento_consultado=doc,
                fecha_consulta=fecha_consulta,
                fecha_dato_fuente=None,
                resultado="FALLA_FUENTE",
                detalle=None,
            )
        )
    else:
        results_sanc = res_sanc.get("results") if isinstance(res_sanc, dict) else None
        total_sanc = res_sanc.get("total") if isinstance(res_sanc, dict) else None
        sanctions_valid = isinstance(res_sanc, dict) and (
            (isinstance(total_sanc, int) and not isinstance(total_sanc, bool) and total_sanc >= 0)
            or isinstance(results_sanc, list)
        )
        if sanctions_valid:
            sanciones_total = max(
                total_sanc
                if isinstance(total_sanc, int) and not isinstance(total_sanc, bool)
                else 0,
                len(results_sanc) if isinstance(results_sanc, list) else 0,
            )
            if sanciones_total > 0:
                requiere_revision = True
                alertas.append(
                    "SECOP presenta una coincidencia de sanciones; identidad, estado y efecto jurídico "
                    "requieren revisión humana."
                )
        else:
            fallo_fuente = True
            alertas.append("Respuesta SECOP Sanciones incompleta o ambigua; requiere revisión humana.")
        verificaciones.append(
            VerificacionFuenteDTO(
                fuente="SECOP_SANCIONES",
                metodo="CROMA_API",
                endpoint=ENDPOINT_SECOP_SANCIONES,
                documento_consultado=doc,
                fecha_consulta=fecha_consulta,
                fecha_dato_fuente=None,
                resultado="CONSULTADA" if sanctions_valid else "FALLA_FUENTE",
                detalle=None,
            )
        )

    es_pep: bool | None = False
    pep_results = await asyncio.gather(
        *(gateway.get_pep_person(d) for d in documentos_pep_a_consultar),
        return_exceptions=True,
    )
    for pep_doc, res_pep in zip(documentos_pep_a_consultar, pep_results, strict=True):
        if isinstance(res_pep, BaseException):
            fallo_fuente = True
            es_pep = None
            alertas.append("Falla de fuente externa Función Pública PEP (ADR-0004); requiere revisión humana.")
            verificaciones.append(
                VerificacionFuenteDTO(
                    fuente="PEP",
                    metodo="CROMA_API",
                    endpoint=ENDPOINT_PEP,
                    documento_consultado=pep_doc,
                    fecha_consulta=fecha_consulta,
                    fecha_dato_fuente=None,
                    resultado="FALLA_FUENTE",
                    detalle=None,
                )
            )
            continue
        pep_valid = isinstance(res_pep, dict) and isinstance(res_pep.get("found"), bool)
        if pep_valid and res_pep["found"]:
            pep_valid = isinstance(res_pep.get("exposed_now"), bool) and isinstance(
                res_pep.get("related_to_exposed_now"), bool
            )
        if not pep_valid:
            fallo_fuente = True
            es_pep = None
            alertas.append("Respuesta PEP incompleta o ambigua; requiere revisión humana.")
        elif res_pep["found"] and (
            res_pep["exposed_now"] or res_pep["related_to_exposed_now"]
        ):
            es_pep = True
            requiere_revision = True
            alertas.append(
                "PEP o posible vínculo reportado; identidad, vigencia y efecto requieren revisión humana."
            )
        verificaciones.append(
            VerificacionFuenteDTO(
                fuente="PEP",
                metodo="CROMA_API",
                endpoint=ENDPOINT_PEP,
                documento_consultado=pep_doc,
                fecha_consulta=fecha_consulta,
                fecha_dato_fuente=None,
                resultado="CONSULTADA" if pep_valid else "FALLA_FUENTE",
                detalle=None,
            )
        )

    if not regimen_aplicable_determinado:
        alertas.append(
            "Régimen legal aplicable no está modelado para esta operación; requiere revisión humana "
            "antes de considerar validada la habilitación del proveedor."
        )

    # No se infiere un régimen legal ni se bloquea por alertas sin evidencia habilitante.
    veredicto: VeredictoControlPrevio
    if fallo_fuente:
        veredicto = "PENDIENTE_REVISION_HUMANA"
    elif not incluir_rues_live or not rues_matched:
        veredicto = "PENDIENTE_REVISION_HUMANA"
    elif requiere_revision or not regimen_aplicable_determinado:
        veredicto = "PENDIENTE_REVISION_HUMANA"
    else:
        veredicto = "VALIDADO"

    estado_fuentes: EstadoFuentesBidder
    if fallo_fuente:
        estado_fuentes = "PENDIENTE_FALLA_FUENTE"
    elif not incluir_rues_live:
        estado_fuentes = "NO_CONSULTADA"
    else:
        estado_fuentes = "VERIFICADA"

    return BidderEnriquecidoDTO(
        **bidder_row,
        control_previo=ControlPrevioBidderDTO(
            veredicto=veredicto,
            estado_fuentes=estado_fuentes,
            estado_matricula_rues=estado_matricula,
            fecha_constitucion_rues=fecha_constitucion,
            creada_post_sismo=creada_post_sismo,
            ciiu_principal=ciiu_principal,
            ciiu_coherente_con_rubro=ciiu_coherente,
            contratos_previos_secop=contratos_previos,
            sanciones_secop=sanciones_total,
            es_pep_o_vinculado=es_pep,
            alertas=alertas,
            verificaciones=verificaciones,
        ),
    )


async def obtener_detalle_proceso_y_bidders(
    record_id: str,
    *,
    gateway: CromaGateway,
    today: date,
    enriquecer_bidders: bool = True,
    incluir_rues_live: bool = True,
) -> DetalleProcesoBiddersResponse | None:
    proc_data = await gateway.get_process_record(record_id)
    if not proc_data.get("found") or not isinstance(proc_data.get("process"), dict):
        return None

    raw = proc_data["process"]
    as_of = proc_data.get("as_of") if isinstance(proc_data.get("as_of"), str) else None
    proc_id = str(raw.get("id") or record_id)

    join_key = str(raw.get("notice_uid") or proc_id)
    bidders_data = await gateway.search_bidders(join_key, per_page=100)
    bidders_results = bidders_data.get("results")
    raw_bidders: list[dict[str, Any]] = (
        [r for r in bidders_results if isinstance(r, dict)]
        if isinstance(bidders_results, list)
        else []
    )
    # Si por notice_uid no trajo filas y notice_uid != proc_id, intenta por proc_id directo
    if not raw_bidders and join_key != proc_id:
        bidders_fallback = await gateway.search_bidders(proc_id, per_page=100)
        fb_results = bidders_fallback.get("results")
        if isinstance(fb_results, list):
            raw_bidders = [r for r in fb_results if isinstance(r, dict)]

    bidders_norm = normalizar_bidders_con_polars(raw_bidders, fallback_process_id=proc_id)

    puntaje, nivel_raw, evidencias, rubro = evaluar_proceso_emergencia(raw)
    nivel: NivelEmergencia = "POR_CONFIRMAR" if nivel_raw == "DESCARTADO" else nivel_raw

    responding = max(int(raw.get("unique_responding_providers") or 0), len(bidders_norm))
    estado_sobres = determinar_estado_sobres(
        status=raw.get("status"),
        bid_deadline=raw.get("bid_deadline"),
        responding_count=len(bidders_norm),
        today=today,
    )

    mensaje_sobres: str | None = None
    if estado_sobres == "SOBRES_SELLADOS":
        mensaje_sobres = (
            f"Convocatoria abierta en SECOP: las ofertas permanecen selladas hasta "
            f"{raw.get('bid_deadline')} y aún no hay bidders públicos."
        )

    proceso_dto = ProcesoEmergenciaItemDTO(
        id=proc_id,
        plataforma=str(raw.get("platform") or "secop_ii"),
        notice_uid=raw.get("notice_uid"),
        referencia=raw.get("reference"),
        url_secop=raw.get("url"),
        entidad=EntidadCompradoraDTO(
            nombre=clean_entity_name(raw.get("entity")),
            nit=raw.get("entity_nit"),
            departamento=raw.get("entity_department"),
            municipio=raw.get("entity_city"),
        ),
        objeto=str(raw.get("name") or raw.get("description") or "Proceso sin título").strip(),
        descripcion=raw.get("description"),
        modalidad=raw.get("modality"),
        justificacion_modalidad=raw.get("modality_justification") or raw.get("modality_cause"),
        unspsc_code=raw.get("unspsc_code"),
        valor_base_cop=int(round(float(raw.get("base_price") or 0))),
        estado_proceso=raw.get("status"),
        estado_apertura=raw.get("opening_status"),
        adjudicado=bool(raw.get("awarded")),
        fecha_publicacion=raw.get("published_date"),
        fecha_cierre_ofertas=raw.get("bid_deadline"),
        clasificacion_emergencia=ClasificacionEmergenciaDTO(
            nivel=nivel,
            puntaje=puntaje,
            metodo="HEURISTICA_NORMATIVA_Y_TEXTO",
            rubro_sugerido=rubro,
            evidencias=evidencias
            or ["Consultado individualmente por identificador de proceso en SECOP."],
        ),
        bidders_resumen=BiddersResumenFilaDTO(
            estado_sobres=estado_sobres,
            proveedores_respondientes_reportados=responding,
        ),
    )

    bidders_enriquecidos = list(
        await asyncio.gather(
            *(
                _enriquecer_un_bidder(
                    b_row,
                    rubro_id=rubro.id,
                    gateway=gateway,
                    enriquecer=enriquecer_bidders,
                    incluir_rues_live=incluir_rues_live,
                    today=today,
                )
                for b_row in bidders_norm
            )
        )
    )

    con_alertas = sum(
        1
        for b in bidders_enriquecidos
        if b.control_previo.veredicto != "VALIDADO" or len(b.control_previo.alertas) > 0
    )

    return DetalleProcesoBiddersResponse(
        as_of=as_of,
        proceso=proceso_dto,
        estado_sobres=estado_sobres,
        mensaje_sobres=mensaje_sobres,
        bidders_total=len(bidders_enriquecidos),
        bidders_con_alertas=con_alertas,
        bidders=bidders_enriquecidos,
    )
