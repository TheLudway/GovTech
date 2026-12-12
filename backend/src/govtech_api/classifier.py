from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any, Literal

import polars as pl

from govtech_api.schemas import (
    BiddersResumenFilaDTO,
    ClasificacionEmergenciaDTO,
    EntidadCompradoraDTO,
    EstadoSobres,
    ListadoProcesosEmergenciaResponse,
    NivelEmergencia,
    ProcesoEmergenciaItemDTO,
    ResumenListadoEmergenciaDTO,
    RubroSugeridoDTO,
)

FECHA_SISMO = "2026-08-10"

ESTADOS_INACTIVOS: frozenset[str] = frozenset(
    {
        "borrador",
        "cancelado",
        "descartado",
        "terminado",
        "liquidado",
        "revocado",
        "desierto",
    }
)

# 16 departamentos del alcance de la emergencia económica (normalizados sin tildes)
DEPARTAMENTOS_EMERGENCIA: frozenset[str] = frozenset(
    {
        "choco",
        "antioquia",
        "caldas",
        "risaralda",
        "quindio",
        "valle del cauca",
        "tolima",
        "cauca",
        "narino",
        "huila",
        "santander",
        "cundinamarca",
        "cordoba",
        "sucre",
        "bolivar",
        "boyaca",
    }
)

ANCLAS_SISMO: tuple[tuple[str, str], ...] = (
    ("sismo", "Mención explícita de 'sismo'"),
    ("terremoto", "Mención explícita de 'terremoto'"),
    ("10 de agosto", "Referencia temporal '10 de agosto'"),
    ("decreto 1261", "Cita Decreto 1261 de declaratoria de emergencia"),
    ("decreto 1348", "Cita Decreto 1348 de alcance territorial"),
    ("decreto 1379", "Cita Decreto Legislativo 1379 (Fondo Milagro)"),
    ("fondo milagro", "Mención directa a Fondo Milagro"),
    ("plan de accion especifico", "Mención a Plan de Acción Específico (PAE)"),
)

TERMINOS_RESPUESTA_HUMANITARIA: tuple[tuple[str, str], ...] = (
    ("calamidad publica", "Mención a calamidad pública"),
    ("ley 1523", "Cita Ley 1523 de gestión del riesgo de desastres"),
    ("damnificad", "Atención a población damnificada"),
    ("albergue", "Infraestructura de albergue temporal"),
    ("ayuda humanitaria", "Asistencia / ayuda humanitaria"),
    ("kit alimentario", "Suministro de kits alimentarios"),
    ("carrotanque", "Suministro de agua mediante carrotanque"),
    ("potabilizadora", "Planta o sistema de agua potabilizadora"),
    ("demolicion", "Obras de demolición por colapso o riesgo"),
    ("riesgo de desastres", "Gestión del riesgo de desastres y emergencias"),
)

RUBROS_PAE: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "RUB-AGUA": (
        "Agua y Saneamiento",
        ("V1.4710", "V1.4017", "V1.4018", "V1.831015"),
        ("acueducto", "potabilizadora", "agua potable", "carrotanque", "alcantarillado", "tanque"),
    ),
    "RUB-ALOJ": (
        "Alojamiento Temporal e Infraestructura",
        ("V1.72", "V1.95", "V1.30"),
        ("albergue", "vivienda", "demolicion", "adecuacion", "reconstruccion", "carpa", "instituciones educativas"),
    ),
    "RUB-SALUD": (
        "Salud y Atención Médica",
        ("V1.42", "V1.51", "V1.85"),
        ("medicamento", "insumos medicos", "ambulancia", "hospitalaria", "biomedico"),
    ),
    "RUB-ALIM": (
        "Asistencia Alimentaria y Humanitaria",
        ("V1.50", "V1.931316"),
        ("alimentario", "raciones", "kit humanitario", "ayuda humanitaria", "mercado"),
    ),
    "RUB-PREV": (
        "Gestión del Riesgo y Monitoreo",
        ("V1.4512", "V1.4111", "V1.8110"),
        ("riesgo de desastres", "amenazas", "monitoreo", "dron", "geografica", "bomberos", "defensa civil"),
    ),
}


def strip_accents(value: str) -> str:
    nfkd = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def clean_entity_name(raw_name: str | None) -> str:
    if not raw_name:
        return "Entidad sin nombre"
    cleaned = re.sub(r"[\s/\*]+$", "", raw_name.strip())
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned or "Entidad sin nombre"


def inferir_rubro_pae(unspsc_code: str | None, texto_norm: str) -> RubroSugeridoDTO:
    code = (unspsc_code or "").upper()
    for rubro_id, (nombre, prefijos_unspsc, keywords) in RUBROS_PAE.items():
        if any(kw in texto_norm for kw in keywords):
            return RubroSugeridoDTO(id=rubro_id, nombre=nombre)
        if code and any(code.startswith(pref) for pref in prefijos_unspsc):
            return RubroSugeridoDTO(id=rubro_id, nombre=nombre)
    return RubroSugeridoDTO(id="RUB-GEN", nombre="Atención General de Emergencia")


def evaluar_proceso_emergencia(row: dict[str, Any]) -> tuple[int, NivelEmergencia | Literal["DESCARTADO"], list[str], RubroSugeridoDTO]:
    published = str(row.get("published_date") or "")
    if not published or published < FECHA_SISMO:
        return 0, "DESCARTADO", [], RubroSugeridoDTO(id="RUB-GEN", nombre="Atención General de Emergencia")

    texto_norm = strip_accents(
        f"{row.get('name') or ''} {row.get('description') or ''}"
    )
    entidad_norm = strip_accents(str(row.get("entity") or ""))
    depto_norm = strip_accents(str(row.get("entity_department") or ""))
    just_norm = strip_accents(
        f"{row.get('modality_justification') or ''} {row.get('modality_cause') or ''} {row.get('modality') or ''}"
    )

    puntaje = 0
    evidencias: list[str] = []

    tiene_ancla = False
    for patron, etiqueta in ANCLAS_SISMO:
        if patron in texto_norm:
            puntaje += 65
            tiene_ancla = True
            evidencias.append(etiqueta)
            break

    tiene_urgencia_juridica = False
    if "urgencia manifiesta" in just_norm or "urgencia manifiesta" in texto_norm:
        puntaje += 45
        tiene_urgencia_juridica = True
        evidencias.append("Causal jurídica: Urgencia manifiesta")

    terminos_detectados = 0
    for patron, etiqueta in TERMINOS_RESPUESTA_HUMANITARIA:
        if patron in texto_norm:
            puntaje += 25 if terminos_detectados == 0 else 10
            terminos_detectados += 1
            evidencias.append(etiqueta)
            if terminos_detectados >= 2:
                break

    if depto_norm in DEPARTAMENTOS_EMERGENCIA and (tiene_ancla or tiene_urgencia_juridica or terminos_detectados > 0):
        puntaje += 15
        evidencias.append(f"Departamento cubierto por emergencia: {row.get('entity_department')}")

    # Regla anti-falsos positivos: turnos rutinarios de urgencias hospitalarias o simulacros
    es_hospital = any(tok in entidad_norm for tok in ("hospital", "e.s.e", "ese ", "salud"))
    es_turno_rutinario = any(
        tok in texto_norm for tok in ("enfermeria", "consulta externa", "turno", "auxiliar de enfermeria")
    )
    if not tiene_ancla and not tiene_urgencia_juridica:
        if (es_hospital and es_turno_rutinario) or "simulacro" in texto_norm:
            puntaje = max(0, puntaje - 55)

    if not tiene_ancla:
        puntaje = min(puntaje, 68)
    else:
        puntaje = min(100, puntaje)
    rubro = inferir_rubro_pae(row.get("unspsc_code"), texto_norm)

    if puntaje >= 70:
        return puntaje, "CONFIRMADO", evidencias, rubro
    if puntaje >= 40:
        return puntaje, "PROBABLE", evidencias, rubro
    if puntaje >= 25:
        return puntaje, "POR_CONFIRMAR", evidencias, rubro
    return puntaje, "DESCARTADO", evidencias, rubro


def determinar_estado_sobres(
    *,
    status: str | None,
    bid_deadline: str | None,
    responding_count: int,
    today: date,
) -> EstadoSobres:
    status_norm = strip_accents(status or "")
    if (
        status_norm in ("publicado", "convocado")
        and bid_deadline is not None
        and bid_deadline > today.isoformat()
        and responding_count == 0
    ):
        return "SOBRES_SELLADOS"
    return "OFERTAS_ABIERTAS"


def mapear_proceso_dto(
    raw: dict[str, Any],
    *,
    clasificacion: ClasificacionEmergenciaDTO,
    estado_sobres: EstadoSobres,
    proveedores_respondientes: int,
) -> ProcesoEmergenciaItemDTO:
    """Traduce un proceso crudo de CROMA al contrato estable que consume el Frontend."""
    return ProcesoEmergenciaItemDTO(
        id=str(raw.get("id") or ""),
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
        clasificacion_emergencia=clasificacion,
        bidders_resumen=BiddersResumenFilaDTO(
            estado_sobres=estado_sobres,
            proveedores_respondientes_reportados=proveedores_respondientes,
        ),
    )


def _listado_vacio(as_of: str | None) -> ListadoProcesosEmergenciaResponse:
    return ListadoProcesosEmergenciaResponse(
        as_of=as_of,
        resumen=ResumenListadoEmergenciaDTO(
            total_procesos=0,
            monto_estimado_total_cop=0,
            confirmados=0,
            probables=0,
            por_confirmar=0,
        ),
        items=[],
    )


def construir_listado_con_polars(
    raw_rows: list[dict[str, Any]],
    *,
    as_of: str | None,
    today: date,
    solo_activos: bool = True,
    nivel_filtro: NivelEmergencia | None = None,
    rubro_id_filtro: str | None = None,
    departamento_filtro: str | None = None,
    estado_proceso_filtro: str | None = None,
    limit: int = 40,
) -> ListadoProcesosEmergenciaResponse:
    # Normalización y deduplicación tabular con Polars
    records_for_df: list[dict[str, Any]] = []
    extra_by_id: dict[str, tuple[list[str], RubroSugeridoDTO, dict[str, Any]]] = {}

    for raw in raw_rows:
        proc_id = str(raw.get("id") or "").strip()
        if not proc_id:
            continue
        puntaje, nivel, evidencias, rubro = evaluar_proceso_emergencia(raw)
        extra_by_id.setdefault(proc_id, (evidencias, rubro, raw))
        records_for_df.append(
            {
                "id": proc_id,
                "department_norm": strip_accents(str(raw.get("entity_department") or "")),
                "status": raw.get("status"),
                "status_norm": strip_accents(str(raw.get("status") or "")),
                "published_date": raw.get("published_date"),
                "bid_deadline": raw.get("bid_deadline"),
                "base_price_cop": int(round(float(raw.get("base_price") or 0))),
                "responding_providers": int(raw.get("unique_responding_providers") or 0),
                "rubro_id": rubro.id,
                "puntaje": puntaje,
                "nivel": nivel,
            }
        )

    if not records_for_df:
        return _listado_vacio(as_of)

    df = (
        pl.DataFrame(records_for_df)
        .unique(subset=["id"], maintain_order=True)
        .filter(pl.col("nivel") != "DESCARTADO")
    )

    if solo_activos:
        df = df.filter(~pl.col("status_norm").is_in(list(ESTADOS_INACTIVOS)))
    if nivel_filtro is not None:
        df = df.filter(pl.col("nivel") == nivel_filtro)
    if rubro_id_filtro:
        df = df.filter(pl.col("rubro_id") == rubro_id_filtro.strip().upper())
    if departamento_filtro:
        df = df.filter(pl.col("department_norm") == strip_accents(departamento_filtro.strip()))
    if estado_proceso_filtro:
        df = df.filter(pl.col("status_norm") == strip_accents(estado_proceso_filtro.strip()))

    df = df.sort(["puntaje", "published_date"], descending=[True, True], nulls_last=True)

    total_procesos = df.height
    monto_total = int(df["base_price_cop"].sum()) if total_procesos > 0 else 0
    confirmados = df.filter(pl.col("nivel") == "CONFIRMADO").height
    probables = df.filter(pl.col("nivel") == "PROBABLE").height
    por_confirmar = df.filter(pl.col("nivel") == "POR_CONFIRMAR").height

    df_page = df.head(max(1, limit))

    items: list[ProcesoEmergenciaItemDTO] = []
    for row in df_page.to_dicts():
        evidencias, rubro, raw = extra_by_id[str(row["id"])]
        nivel_val: NivelEmergencia = row["nivel"]
        responding = int(row["responding_providers"])
        items.append(
            mapear_proceso_dto(
                raw,
                clasificacion=ClasificacionEmergenciaDTO(
                    nivel=nivel_val,
                    puntaje=int(row["puntaje"]),
                    metodo="HEURISTICA_NORMATIVA_Y_TEXTO",
                    rubro_sugerido=rubro,
                    evidencias=evidencias,
                ),
                estado_sobres=determinar_estado_sobres(
                    status=row["status"],
                    bid_deadline=row["bid_deadline"],
                    responding_count=responding,
                    today=today,
                ),
                proveedores_respondientes=responding,
            )
        )

    return ListadoProcesosEmergenciaResponse(
        as_of=as_of,
        resumen=ResumenListadoEmergenciaDTO(
            total_procesos=total_procesos,
            monto_estimado_total_cop=monto_total,
            confirmados=confirmados,
            probables=probables,
            por_confirmar=por_confirmar,
        ),
        items=items,
    )
