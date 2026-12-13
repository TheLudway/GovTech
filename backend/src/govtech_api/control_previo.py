from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from datetime import date
from typing import Any
from uuid import uuid4

from govtech_api.bitacora import BitacoraAuditable, BitacoraEntradaDTO
from govtech_api.control_previo_schemas import (
    ContextoOperacionDTO,
    CrearPoliticaTopeRequest,
    CrearValidacionRequest,
    EstadoRegimen,
    EstadoValidacion,
    EvaluarTrayectoriaRequest,
    InhabilidadLegalInputDTO,
    ModalidadContratacion,
    PoliticaTopeIndividualDTO,
    RegimenContractual,
    RegistrarAsignacionProveedorRequest,
    RegistroConsultaLegalDTO,
    ResolucionHumanaRegistroDTO,
    ResolverRegimenRequest,
    ResolverRevisionHumanaRequest,
    ResultadoConsultaLegal,
    ValidacionProveedorDTO,
    VerificarLegalRequest,
    VigenciaEstadoConsulta,
)
from govtech_api.croma_gateway import CromaGateway, CromaUpstreamError

_MOTIVO_VERIFICACION_PENDIENTE = "Pendiente verificación legal y de trayectoria del proveedor."
_MODALIDADES_SELECCION_LEY_80: frozenset[ModalidadContratacion] = frozenset(
    {"LICITACION_PUBLICA", "SELECCION_ABREVIADA", "MINIMA_CUANTIA"}
)
_MODALIDADES_LEY_80_RUES_VIGENTE: frozenset[ModalidadContratacion] = frozenset(
    {"LICITACION_PUBLICA", "SELECCION_ABREVIADA", "MINIMA_CUANTIA", "OTRA"}
)


def _detectar_contradiccion_regimen(
    contexto: ContextoOperacionDTO,
    regimen: RegimenContractual,
) -> str | None:
    if contexto.actor_tipo == "PUBLICO" and regimen == "DERECHO_PRIVADO_NO_ESTATAL":
        return (
            f"Contradicción de régimen: un actor PUBLICO con fondos {contexto.origen_fondos} "
            "no puede regirse por DERECHO_PRIVADO_NO_ESTATAL."
        )
    if (
        contexto.actor_tipo in {"PRIVADO", "ONG", "COOPERANTE"}
        and contexto.origen_fondos in {"PRIVADO", "COOPERACION"}
        and regimen == "LEY_80_ESTATUTO_GENERAL"
    ):
        return (
            f"Contradicción de régimen: un actor {contexto.actor_tipo} con fondos "
            f"{contexto.origen_fondos} no se rige por LEY_80_ESTATUTO_GENERAL."
        )
    if regimen == "LEY_80_ESTATUTO_GENERAL" and contexto.modalidad == "DERECHO_PRIVADO_EMERGENCIA":
        return (
            "Contradicción de régimen: LEY_80_ESTATUTO_GENERAL es incompatible con "
            "la modalidad DERECHO_PRIVADO_EMERGENCIA."
        )
    if (
        regimen in {"LEY_1523_DERECHO_PRIVADO", "DERECHO_PRIVADO_NO_ESTATAL"}
        and contexto.modalidad in _MODALIDADES_SELECCION_LEY_80
    ):
        return (
            f"Contradicción de régimen: {regimen} es incompatible con la modalidad "
            f"de selección pública {contexto.modalidad}."
        )
    return None


def _calcular_reglas_regimen(
    regimen: RegimenContractual,
    modalidad: ModalidadContratacion,
) -> tuple[bool, bool]:
    if regimen == "SIN_DETERMINAR":
        return False, False
    exento_rup = modalidad == "CONTRATACION_DIRECTA" or regimen in {
        "LEY_1523_DERECHO_PRIVADO",
        "DERECHO_PRIVADO_NO_ESTATAL",
    }
    requiere_rues_vigente = (
        regimen == "LEY_80_ESTATUTO_GENERAL" and modalidad in _MODALIDADES_LEY_80_RUES_VIGENTE
    )
    return exento_rup, requiere_rues_vigente


def _minimizar_identificador(doc_limpio: str) -> str:
    """Conserva NIT empresarial de 9 dígitos que inicia en 8/9; enmascara otros documentos."""
    if len(doc_limpio) == 9 and doc_limpio[0] in {"8", "9"}:
        return doc_limpio
    if len(doc_limpio) > 4:
        return f"***{doc_limpio[-4:]}"
    if doc_limpio:
        return f"***{doc_limpio[-1:]}"
    return "***"


def _parse_year(raw: Any) -> int | None:
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return int(raw.strip())
    return None


def _append_unique(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def _es_bloqueo_duro_inhabilidad(hallazgo: InhabilidadLegalInputDTO) -> bool:
    return (
        hallazgo.tipo_hallazgo == "INHABILIDAD_LEGAL"
        and hallazgo.fuente_oficial_vigente
        and hallazgo.identidad_inequivoca
        and hallazgo.aplicable_al_regimen
        and (not hallazgo.requiere_firmeza or hallazgo.en_firme)
    )


class ControlPrevioService:
    """Seam único de aplicación para el control previo de proveedores y su bitácora auditable."""

    def __init__(
        self,
        croma_gateway: CromaGateway,
        today: Callable[[], date] | None = None,
    ) -> None:
        self._croma_gateway = croma_gateway
        self._today = today or date.today
        self._bitacora = BitacoraAuditable()
        self._validaciones: dict[str, ValidacionProveedorDTO] = {}
        self._politicas_tope: list[PoliticaTopeIndividualDTO] = []
        self._asignaciones_acumuladas: dict[tuple[str, str], int] = {}

    def iniciar_validacion(self, req: CrearValidacionRequest) -> ValidacionProveedorDTO:
        validacion_id = f"VAL-{uuid4().hex[:12].upper()}"
        ctx = req.contexto
        regimen_declarado = ctx.regimen_declarado
        fundamento = (ctx.fundamento_regimen or "").strip()

        estado_regimen: EstadoRegimen
        regimen_aplicable: RegimenContractual
        motivos_regimen: list[str] = []

        if regimen_declarado is None or regimen_declarado == "SIN_DETERMINAR":
            estado_regimen = "SIN_RESOLVER"
            regimen_aplicable = "SIN_DETERMINAR"
            motivos_regimen.append(
                "Régimen contractual no declarado (SIN_DETERMINAR); requiere Revisión Humana."
            )
        else:
            contradiccion = _detectar_contradiccion_regimen(ctx, regimen_declarado)
            if contradiccion is not None:
                estado_regimen = "CONTRADICTORIO"
                regimen_aplicable = "SIN_DETERMINAR"
                motivos_regimen.append(contradiccion)
            elif not fundamento:
                estado_regimen = "SIN_RESOLVER"
                regimen_aplicable = "SIN_DETERMINAR"
                motivos_regimen.append(
                    "Falta el fundamento normativo del régimen contractual declarado."
                )
            else:
                estado_regimen = "DEFINIDO"
                regimen_aplicable = regimen_declarado

        exento_rup, requiere_rues_vigente = _calcular_reglas_regimen(
            regimen_aplicable, ctx.modalidad
        )
        motivos_pendientes = [*motivos_regimen, _MOTIVO_VERIFICACION_PENDIENTE]

        entrada = self._bitacora.registrar(
            fecha=self._today().isoformat(),
            tipo_evento="INICIO_VALIDACION_REGIMEN",
            responsable=req.responsable.strip() or "Actor",
            validacion_id=validacion_id,
            resumen=(
                f"Inicio de validación para proveedor {req.proveedor_id} "
                f"({req.proveedor_documento}): estado_regimen={estado_regimen}, "
                f"regimen_aplicable={regimen_aplicable}."
            ),
            evidencia_ref=fundamento or "SIN_FUNDAMENTO_DECLARADO",
        )

        validacion = ValidacionProveedorDTO(
            validacion_id=validacion_id,
            proveedor_id=req.proveedor_id,
            proveedor_documento=req.proveedor_documento,
            contexto=ctx,
            estado_regimen=estado_regimen,
            regimen_aplicable=regimen_aplicable,
            exento_rup=exento_rup,
            requiere_renovacion_rues_vigente=requiere_rues_vigente,
            estado_validacion="PENDIENTE DE REVISIÓN HUMANA",
            bloquea_asignacion=True,
            autoriza_operacion=False,
            motivos_pendientes=motivos_pendientes,
            alertas_no_bloqueantes=[],
            historial_resoluciones=[],
            bitacora_seqs=[entrada.seq],
        )
        self._validaciones[validacion_id] = validacion
        return validacion

    def resolver_regimen_humano(
        self,
        validacion_id: str,
        req: ResolverRegimenRequest,
    ) -> ValidacionProveedorDTO:
        actual = self._validaciones.get(validacion_id)
        if actual is None:
            raise KeyError(f"Validación '{validacion_id}' no encontrada.")

        if req.regimen_aplicable == "SIN_DETERMINAR":
            raise ValueError("El régimen aplicable resuelto no puede ser SIN_DETERMINAR.")
        if not req.responsable.strip():
            raise ValueError("El responsable de la resolución humana es obligatorio.")
        if not req.fundamento.strip():
            raise ValueError("El fundamento normativo es obligatorio.")
        if not req.motivo.strip():
            raise ValueError("El motivo de la resolución humana es obligatorio.")
        if not req.evidencia_ref.strip():
            raise ValueError("La referencia de evidencia es obligatoria.")

        contradiccion = _detectar_contradiccion_regimen(actual.contexto, req.regimen_aplicable)
        if contradiccion is not None:
            raise ValueError(contradiccion)

        fecha_resolucion = (
            req.fecha.strip() if req.fecha and req.fecha.strip() else self._today().isoformat()
        )
        registro = ResolucionHumanaRegistroDTO(
            etapa="REGIMEN_CONTRACTUAL",
            estado_previo=actual.estado_regimen,
            regimen_previo=actual.regimen_aplicable,
            nuevo_estado="DEFINIDO",
            regimen_nuevo=req.regimen_aplicable,
            responsable=req.responsable.strip(),
            motivo=req.motivo.strip(),
            evidencia_ref=req.evidencia_ref.strip(),
            fecha=fecha_resolucion,
        )

        exento_rup, requiere_rues_vigente = _calcular_reglas_regimen(
            req.regimen_aplicable, actual.contexto.modalidad
        )

        entrada = self._bitacora.registrar(
            fecha=fecha_resolucion,
            tipo_evento="RESOLUCION_HUMANA_REGIMEN",
            responsable=req.responsable.strip(),
            validacion_id=validacion_id,
            resumen=(
                f"Resolución humana de régimen: {actual.estado_regimen}/{actual.regimen_aplicable} "
                f"-> DEFINIDO/{req.regimen_aplicable}. Fundamento: {req.fundamento.strip()}. "
                f"Motivo: {req.motivo.strip()}."
            ),
            evidencia_ref=req.evidencia_ref.strip(),
        )

        actualizada = actual.model_copy(
            update={
                "estado_regimen": "DEFINIDO",
                "regimen_aplicable": req.regimen_aplicable,
                "exento_rup": exento_rup,
                "requiere_renovacion_rues_vigente": requiere_rues_vigente,
                "estado_validacion": "PENDIENTE DE REVISIÓN HUMANA",
                "bloquea_asignacion": True,
                "motivos_pendientes": [_MOTIVO_VERIFICACION_PENDIENTE],
                "historial_resoluciones": [*actual.historial_resoluciones, registro],
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._validaciones[validacion_id] = actualizada
        return actualizada

    async def verificar_identidad_y_requisitos_legales(
        self,
        validacion_id: str,
        req: VerificarLegalRequest,
    ) -> ValidacionProveedorDTO:
        actual = self._validaciones.get(validacion_id)
        if actual is None:
            raise KeyError(f"Validación '{validacion_id}' no encontrada.")

        if req.falsedad_documental_confirmada and not (req.evidencia_falsedad_ref or "").strip():
            raise ValueError(
                "La falsedad documental confirmada requiere 'evidencia_falsedad_ref' no vacía."
            )

        hoy = self._today()
        fecha_hoy = hoy.isoformat()
        responsable = req.responsable.strip() or "Sistema / Control Previo"

        if actual.estado_regimen != "DEFINIDO":
            motivos = list(actual.motivos_pendientes)
            _append_unique(
                motivos,
                "Régimen contractual no definido; no es posible completar verificación legal.",
            )
            entrada = self._bitacora.registrar(
                fecha=fecha_hoy,
                tipo_evento="VERIFICACION_LEGAL_BLOQUEADA_POR_REGIMEN",
                responsable=responsable,
                validacion_id=validacion_id,
                resumen=(
                    f"Verificación legal detenida porque estado_regimen={actual.estado_regimen}."
                ),
                evidencia_ref=f"REGIMEN_{actual.estado_regimen}",
            )
            actualizada = actual.model_copy(
                update={
                    "estado_validacion": "PENDIENTE DE REVISIÓN HUMANA",
                    "bloquea_asignacion": True,
                    "autoriza_operacion": False,
                    "motivos_pendientes": motivos,
                    "verificacion_legal_completada": False,
                    "verificacion_legal_limpia": False,
                    "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
                }
            )
            self._validaciones[validacion_id] = actualizada
            return actualizada

        doc_limpio = re.sub(r"\D", "", actual.proveedor_documento)
        identificador_minimizado = _minimizar_identificador(doc_limpio)
        motivos_pendientes: list[str] = []
        alertas_no_bloqueantes = list(actual.alertas_no_bloqueantes)
        antiguedad_rues_fecha = actual.antiguedad_rues_fecha

        requiere_revision = False
        bloqueo_duro = False

        # 1. Consulta de identidad / RUES (sin retener related_parties ni payloads crudos)
        consulta_registro, antiguedad_extraida, revision_rues = await self._consultar_rues_y_registrar(
            doc_limpio=doc_limpio,
            identificador_minimizado=identificador_minimizado,
            fecha_hoy=fecha_hoy,
            anio_actual=hoy.year,
            requiere_renovacion_rues_vigente=actual.requiere_renovacion_rues_vigente,
            req=req,
            motivos_pendientes=motivos_pendientes,
            alertas_no_bloqueantes=alertas_no_bloqueantes,
        )
        if antiguedad_extraida is not None:
            antiguedad_rues_fecha = antiguedad_extraida
        if revision_rues:
            requiere_revision = True

        # 2. Evaluación de RUP según exención del régimen/modalidad
        if actual.exento_rup:
            if req.tiene_rup is False:
                _append_unique(
                    alertas_no_bloqueantes,
                    "Proveedor sin RUP; exento por el régimen/modalidad aplicable (continúa verificación legal).",
                )
        elif req.tiene_rup is not True:
            requiere_revision = True
            _append_unique(
                motivos_pendientes,
                "Falta acreditación de RUP vigente exigido por el régimen contractual.",
            )

        # 3. Evaluación de falsedad documental y hallazgos legales
        if req.falsedad_documental_confirmada:
            bloqueo_duro = True
            evidencia_falsedad = (req.evidencia_falsedad_ref or "").strip()
            _append_unique(
                motivos_pendientes,
                f"Falsedad documental confirmada (evidencia: {evidencia_falsedad}).",
            )

        for hallazgo in req.hallazgos_legales:
            if _es_bloqueo_duro_inhabilidad(hallazgo):
                bloqueo_duro = True
                _append_unique(
                    motivos_pendientes,
                    f"Inhabilidad legal en firme aplicable al régimen ({hallazgo.referencia_evidencia}).",
                )
            else:
                requiere_revision = True
                _append_unique(
                    motivos_pendientes,
                    f"Hallazgo {hallazgo.tipo_hallazgo} ({hallazgo.referencia_evidencia}) sin configuración de Bloqueo Duro; requiere Revisión Humana.",
                )

        estado_validacion: EstadoValidacion
        verificacion_legal_completada: bool
        verificacion_legal_limpia: bool

        if bloqueo_duro:
            estado_validacion = "RECHAZADO"
            verificacion_legal_completada = True
            verificacion_legal_limpia = False
        elif requiere_revision:
            estado_validacion = "PENDIENTE DE REVISIÓN HUMANA"
            verificacion_legal_completada = False
            verificacion_legal_limpia = False
        else:
            estado_validacion = "PENDIENTE DE REVISIÓN HUMANA"
            verificacion_legal_completada = True
            verificacion_legal_limpia = True
            _append_unique(
                motivos_pendientes,
                "Pendiente evaluación de trayectoria y riesgo del proveedor.",
            )

        entrada = self._bitacora.registrar(
            fecha=fecha_hoy,
            tipo_evento="VERIFICACION_IDENTIDAD_Y_LEGAL",
            responsable=responsable,
            validacion_id=validacion_id,
            resumen=(
                f"Verificación legal ({consulta_registro.metodo}): "
                f"resultado={consulta_registro.resultado}, vigencia={consulta_registro.vigencia_estado}, "
                f"verificacion_legal_limpia={verificacion_legal_limpia}, "
                f"bloqueo_duro_legal={bloqueo_duro}, estado_validacion={estado_validacion}."
            ),
            evidencia_ref=consulta_registro.referencia_evidencia,
        )

        actualizada = actual.model_copy(
            update={
                "estado_validacion": estado_validacion,
                "bloquea_asignacion": True,
                "autoriza_operacion": False,
                "motivos_pendientes": motivos_pendientes,
                "alertas_no_bloqueantes": alertas_no_bloqueantes,
                "consultas_legales": [*actual.consultas_legales, consulta_registro],
                "verificacion_legal_completada": verificacion_legal_completada,
                "verificacion_legal_limpia": verificacion_legal_limpia,
                "bloqueo_duro_legal": bloqueo_duro,
                "antiguedad_rues_fecha": antiguedad_rues_fecha,
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._validaciones[validacion_id] = actualizada
        return actualizada

    async def _consultar_rues_y_registrar(
        self,
        *,
        doc_limpio: str,
        identificador_minimizado: str,
        fecha_hoy: str,
        anio_actual: int,
        requiere_renovacion_rues_vigente: bool,
        req: VerificarLegalRequest,
        motivos_pendientes: list[str],
        alertas_no_bloqueantes: list[str],
    ) -> tuple[RegistroConsultaLegalDTO, str | None, bool]:
        if not req.consultar_rues:
            resultado_doc: ResultadoConsultaLegal = (
                "IDENTIDAD_AMBIGUA" if req.identidad_ambigua else "CONFIRMADO"
            )
            vigencia_doc: VigenciaEstadoConsulta
            requiere_rev_doc = False
            if req.identidad_ambigua:
                vigencia_doc = "VENCIDA" if req.respuesta_rues_vencida else "DESCONOCIDA"
                requiere_rev_doc = True
                _append_unique(
                    motivos_pendientes,
                    "Identidad del proveedor ambigua en verificación documental; requiere Revisión Humana.",
                )
            elif req.respuesta_rues_vencida:
                vigencia_doc = "VENCIDA"
                requiere_rev_doc = True
                _append_unique(
                    motivos_pendientes,
                    "Evidencia documental RUES vencida; requiere actualización.",
                )
            else:
                vigencia_doc = "VIGENTE"
            return (
                RegistroConsultaLegalDTO(
                    fuente="RUES",
                    identificador_consultado=identificador_minimizado,
                    metodo="VERIFICACION_DOCUMENTAL",
                    fecha_consulta=fecha_hoy,
                    vigencia_estado=vigencia_doc,
                    resultado=resultado_doc,
                    referencia_evidencia="VERIFICACION_DOCUMENTAL_DIRECTA",
                ),
                None,
                requiere_rev_doc,
            )

        try:
            res_rues = await self._croma_gateway.get_rues_entity_by_nit(doc_limpio)
        except (CromaUpstreamError, Exception) as exc:
            _append_unique(
                motivos_pendientes,
                "Falla al consultar fuente oficial RUES; requiere verificación manual.",
            )
            return (
                RegistroConsultaLegalDTO(
                    fuente="RUES",
                    identificador_consultado=identificador_minimizado,
                    metodo="CROMA_API",
                    fecha_consulta=fecha_hoy,
                    vigencia_estado="DESCONOCIDA",
                    resultado="FALLA_FUENTE",
                    referencia_evidencia=f"RUES_ERROR:{type(exc).__name__}",
                ),
                None,
                True,
            )

        found = bool(res_rues.get("found"))
        raw_entity = res_rues.get("entity")
        entity: dict[str, Any] | None = raw_entity if isinstance(raw_entity, dict) else None
        raw_reg_date = entity.get("registration_date") if entity is not None else None
        antiguedad = (
            raw_reg_date.strip()
            if isinstance(raw_reg_date, str) and raw_reg_date.strip()
            else None
        )

        if req.identidad_ambigua:
            _append_unique(
                motivos_pendientes,
                "Identidad del proveedor ambigua en RUES; requiere confirmación humana.",
            )
            return (
                RegistroConsultaLegalDTO(
                    fuente="RUES",
                    identificador_consultado=identificador_minimizado,
                    metodo="CROMA_API",
                    fecha_consulta=fecha_hoy,
                    vigencia_estado="VENCIDA" if req.respuesta_rues_vencida else "DESCONOCIDA",
                    resultado="IDENTIDAD_AMBIGUA",
                    referencia_evidencia="RUES_IDENTIDAD_AMBIGUA",
                ),
                antiguedad,
                True,
            )

        if not found or entity is None:
            _append_unique(
                motivos_pendientes,
                "Proveedor no encontrado en RUES; requiere Revisión Humana.",
            )
            return (
                RegistroConsultaLegalDTO(
                    fuente="RUES",
                    identificador_consultado=identificador_minimizado,
                    metodo="CROMA_API",
                    fecha_consulta=fecha_hoy,
                    vigencia_estado="VENCIDA" if req.respuesta_rues_vencida else "DESCONOCIDA",
                    resultado="NO_ENCONTRADO",
                    referencia_evidencia="RUES_NO_ENCONTRADO",
                ),
                antiguedad,
                True,
            )

        estado_matricula = str(entity.get("registration_status") or "").strip().upper()
        last_renewed_year = _parse_year(entity.get("last_renewed_year"))
        renovacion_al_dia = last_renewed_year is not None and last_renewed_year >= anio_actual
        requiere_rev = False
        vigencia_estado: VigenciaEstadoConsulta

        if req.respuesta_rues_vencida:
            vigencia_estado = "VENCIDA"
            requiere_rev = True
            _append_unique(
                motivos_pendientes,
                "Respuesta RUES vencida o desactualizada; requiere verificación vigente.",
            )
        elif estado_matricula != "ACTIVA":
            vigencia_estado = (
                "VENCIDA"
                if estado_matricula in {"CANCELADA", "INACTIVA", "SUSPENDIDA"}
                else "DESCONOCIDA"
            )
            requiere_rev = True
            _append_unique(
                motivos_pendientes,
                f"Matrícula RUES en estado '{estado_matricula or 'DESCONOCIDO'}' (no ACTIVA); requiere Revisión Humana.",
            )
        elif renovacion_al_dia:
            vigencia_estado = "VIGENTE"
        else:
            vigencia_estado = (
                "VENCIDA"
                if last_renewed_year is not None and last_renewed_year < anio_actual
                else "DESCONOCIDA"
            )
            if requiere_renovacion_rues_vigente:
                requiere_rev = True
                _append_unique(
                    motivos_pendientes,
                    "Matrícula RUES ACTIVA pero sin evidencia de renovación vigente para el año actual.",
                )
            else:
                _append_unique(
                    alertas_no_bloqueantes,
                    "RUES reporta matrícula ACTIVA sin renovación vigente al año actual (no bloqueante bajo este régimen).",
                )

        evidencia_rues = (
            f"RUES_{estado_matricula or 'SIN_ESTADO'}_RENOV_{last_renewed_year}"
            if last_renewed_year is not None
            else f"RUES_{estado_matricula or 'SIN_ESTADO'}"
        )
        return (
            RegistroConsultaLegalDTO(
                fuente="RUES",
                identificador_consultado=identificador_minimizado,
                metodo="CROMA_API",
                fecha_consulta=fecha_hoy,
                vigencia_estado=vigencia_estado,
                resultado="CONFIRMADO",
                referencia_evidencia=evidencia_rues,
            ),
            antiguedad,
            requiere_rev,
        )

    def _politica_vigente_para(self, fecha_ref: date) -> PoliticaTopeIndividualDTO | None:
        aplicables: list[tuple[int, PoliticaTopeIndividualDTO]] = []
        for idx, politica in enumerate(self._politicas_tope):
            if date.fromisoformat(politica.vigente_desde) <= fecha_ref:
                aplicables.append((idx, politica))
        if not aplicables:
            return None
        _, seleccionada = max(aplicables, key=lambda item: (item[1].vigente_desde, item[0]))
        return seleccionada

    def _con_margen_actualizado(
        self, validacion: ValidacionProveedorDTO
    ) -> ValidacionProveedorDTO:
        doc_limpio = re.sub(r"\D", "", validacion.proveedor_documento)
        acumulado = self._asignaciones_acumuladas.get(
            (validacion.contexto.emergencia_id, doc_limpio), 0
        )
        margen = (
            max(0, validacion.tope_individual_cop - acumulado)
            if validacion.tope_individual_cop is not None
            else None
        )
        if (
            acumulado == validacion.acumulado_proveedor_emergencia_cop
            and margen == validacion.margen_individual_disponible_cop
        ):
            return validacion
        return validacion.model_copy(
            update={
                "acumulado_proveedor_emergencia_cop": acumulado,
                "margen_individual_disponible_cop": margen,
            }
        )

    def registrar_politica_tope(
        self, req: CrearPoliticaTopeRequest
    ) -> PoliticaTopeIndividualDTO:
        version = req.version.strip()
        responsable = req.responsable.strip()
        motivo = req.motivo.strip()
        vigente_desde = req.vigente_desde.strip()

        if not version:
            raise ValueError("La versión de la política es obligatoria.")
        if not responsable:
            raise ValueError("El responsable de la política es obligatorio.")
        if not motivo:
            raise ValueError("El motivo de la política es obligatorio.")
        try:
            date.fromisoformat(vigente_desde)
        except ValueError as exc:
            raise ValueError(
                f"Fecha 'vigente_desde' inválida ({vigente_desde}); use formato yyyy-mm-dd."
            ) from exc

        if any(p.version == version for p in self._politicas_tope):
            raise ValueError(f"La versión de política '{version}' ya se encuentra registrada.")

        politica = PoliticaTopeIndividualDTO(
            version=version,
            vigente_desde=vigente_desde,
            umbral_antiguedad_dias=req.umbral_antiguedad_dias,
            minimo_contratos_acreditados=req.minimo_contratos_acreditados,
            tope_inscripcion_tardia_cop=req.tope_inscripcion_tardia_cop,
            tope_trayectoria_limitada_cop=req.tope_trayectoria_limitada_cop,
            responsable=responsable,
            motivo=motivo,
        )
        self._politicas_tope.append(politica)
        self._bitacora.registrar(
            fecha=self._today().isoformat(),
            tipo_evento="REGISTRO_POLITICA_TOPE_INDIVIDUAL",
            responsable=responsable,
            validacion_id="POLITICA_TOPE",
            resumen=(
                f"Política de Tope Individual '{version}' registrada (vigente_desde={vigente_desde}, "
                f"umbral_antiguedad_dias={politica.umbral_antiguedad_dias}, "
                f"minimo_contratos={politica.minimo_contratos_acreditados}, "
                f"tope_tardia={politica.tope_inscripcion_tardia_cop}, "
                f"tope_limitada={politica.tope_trayectoria_limitada_cop}). Motivo: {motivo}."
            ),
            evidencia_ref=version,
        )
        return politica

    def listar_politicas_tope(self) -> list[PoliticaTopeIndividualDTO]:
        return list(self._politicas_tope)

    def registrar_asignacion_acumulada_emergencia(
        self, req: RegistrarAsignacionProveedorRequest
    ) -> int:
        emergencia_id = req.emergencia_id.strip()
        doc_limpio = re.sub(r"\D", "", req.proveedor_documento)
        if not emergencia_id:
            raise ValueError("El 'emergencia_id' es obligatorio.")
        if not doc_limpio:
            raise ValueError("El documento del proveedor debe contener dígitos.")

        clave = (emergencia_id, doc_limpio)
        nuevo_acumulado = self._asignaciones_acumuladas.get(clave, 0) + req.monto_cop
        self._asignaciones_acumuladas[clave] = nuevo_acumulado

        for vid, val in list(self._validaciones.items()):
            if (
                val.contexto.emergencia_id == emergencia_id
                and re.sub(r"\D", "", val.proveedor_documento) == doc_limpio
            ):
                self._validaciones[vid] = self._con_margen_actualizado(val)

        self._bitacora.registrar(
            fecha=self._today().isoformat(),
            tipo_evento="REGISTRO_ASIGNACION_ACUMULADA",
            responsable=req.responsable.strip() or "Actor",
            validacion_id=f"ASIG-{emergencia_id}",
            resumen=(
                f"Acumulado de asignaciones en emergencia {emergencia_id} para proveedor "
                f"{_minimizar_identificador(doc_limpio)}: +{req.monto_cop} COP -> {nuevo_acumulado} COP."
            ),
            evidencia_ref=f"{emergencia_id}:{_minimizar_identificador(doc_limpio)}",
        )
        return nuevo_acumulado

    async def evaluar_trayectoria_y_senales(
        self,
        validacion_id: str,
        req: EvaluarTrayectoriaRequest,
    ) -> ValidacionProveedorDTO:
        actual = self._validaciones.get(validacion_id)
        if actual is None:
            raise KeyError(f"Validación '{validacion_id}' no encontrada.")

        if actual.estado_validacion == "RECHAZADO" or actual.bloqueo_duro_legal is True:
            return self._con_margen_actualizado(actual)

        hoy = self._today()
        fecha_hoy = hoy.isoformat()
        responsable = req.responsable.strip() or "Sistema / Control Previo"

        if actual.estado_regimen != "DEFINIDO" or not actual.verificacion_legal_limpia:
            motivos = list(actual.motivos_pendientes)
            if actual.estado_regimen != "DEFINIDO":
                _append_unique(
                    motivos,
                    "Régimen contractual no definido; requiere resolución antes de evaluar trayectoria.",
                )
            elif not actual.verificacion_legal_limpia:
                _append_unique(
                    motivos,
                    "Verificación legal previa incompleta o pendiente; requiere Revisión Humana.",
                )
            actualizada = self._con_margen_actualizado(
                actual.model_copy(
                    update={
                        "estado_validacion": "PENDIENTE DE REVISIÓN HUMANA",
                        "bloquea_asignacion": True,
                        "autoriza_operacion": False,
                        "motivos_pendientes": motivos,
                    }
                )
            )
            self._validaciones[validacion_id] = actualizada
            return actualizada

        doc_limpio = re.sub(r"\D", "", actual.proveedor_documento)
        identificador_minimizado = _minimizar_identificador(doc_limpio)
        motivos_pendientes: list[str] = []
        senales_riesgo: list[str] = []
        consultas_nuevas: list[RegistroConsultaLegalDTO] = []
        falla_fuente = False
        contratos_secop = 0

        if req.consultar_secop_y_pep:
            resultados: tuple[
                dict[str, Any] | BaseException,
                dict[str, Any] | BaseException,
                dict[str, Any] | BaseException,
            ] = await asyncio.gather(
                self._croma_gateway.get_secop_profile(doc_limpio),
                self._croma_gateway.search_secop_sanctions(doc_limpio),
                self._croma_gateway.get_pep_person(doc_limpio),
                return_exceptions=True,
            )
            res_profile, res_sanctions, res_pep = resultados

            if isinstance(res_profile, BaseException):
                falla_fuente = True
                _append_unique(
                    motivos_pendientes,
                    "Falla al consultar perfil en SECOP; requiere verificación manual.",
                )
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="SECOP_PERFIL",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="DESCONOCIDA",
                        resultado="FALLA_FUENTE",
                        referencia_evidencia=f"SECOP_PERFIL_ERROR:{type(res_profile).__name__}",
                    )
                )
            else:
                as_contractor = res_profile.get("as_contractor")
                raw_contracts = (
                    as_contractor.get("contracts")
                    if isinstance(as_contractor, dict)
                    else res_profile.get("contracts")
                )
                if (
                    isinstance(raw_contracts, int)
                    and not isinstance(raw_contracts, bool)
                    and raw_contracts >= 0
                ):
                    contratos_secop = raw_contracts
                found_secop = bool(res_profile.get("found"))
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="SECOP_PERFIL",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="VIGENTE",
                        resultado="CONFIRMADO" if found_secop else "NO_ENCONTRADO",
                        referencia_evidencia=f"SECOP_CONTRATOS_{contratos_secop}",
                    )
                )

            if isinstance(res_sanctions, BaseException):
                falla_fuente = True
                _append_unique(
                    motivos_pendientes,
                    "Falla al consultar sanciones en SECOP; requiere verificación manual.",
                )
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="SECOP_SANCIONES",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="DESCONOCIDA",
                        resultado="FALLA_FUENTE",
                        referencia_evidencia=f"SECOP_SANCIONES_ERROR:{type(res_sanctions).__name__}",
                    )
                )
            else:
                raw_results = res_sanctions.get("results")
                num_sanciones = len(raw_results) if isinstance(raw_results, list) else 0
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="SECOP_SANCIONES",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="VIGENTE",
                        resultado="CONFIRMADO",
                        referencia_evidencia=f"SECOP_SANCIONES_{num_sanciones}",
                    )
                )
                if num_sanciones > 0:
                    _append_unique(
                        senales_riesgo,
                        f"Sanciones registradas en SECOP ({num_sanciones}) sin causal legal de Bloqueo Duro confirmada.",
                    )

            if isinstance(res_pep, BaseException):
                falla_fuente = True
                _append_unique(
                    motivos_pendientes,
                    "Falla al consultar fuente PEP; requiere verificación manual.",
                )
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="PEP",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="DESCONOCIDA",
                        resultado="FALLA_FUENTE",
                        referencia_evidencia=f"PEP_ERROR:{type(res_pep).__name__}",
                    )
                )
            else:
                # Minimización: nunca almacenar payloads crudos de PEP ni PII de terceros.
                exposed_now = bool(res_pep.get("exposed_now"))
                related_to_exposed = bool(res_pep.get("related_to_exposed_now"))
                coincidencia_pep = exposed_now or related_to_exposed
                consultas_nuevas.append(
                    RegistroConsultaLegalDTO(
                        fuente="PEP",
                        identificador_consultado=identificador_minimizado,
                        metodo="CROMA_API",
                        fecha_consulta=fecha_hoy,
                        vigencia_estado="VIGENTE",
                        resultado="CONFIRMADO",
                        referencia_evidencia=(
                            "PEP_COINCIDENCIA" if coincidencia_pep else "PEP_SIN_COINCIDENCIA"
                        ),
                    )
                )
                if coincidencia_pep:
                    _append_unique(
                        senales_riesgo,
                        "Coincidencia PEP (persona expuesta o relacionada) pendiente de Revisión Humana.",
                    )

        contratos_alternativos = sum(
            ev.contratos_acreditados for ev in req.evidencia_alternativa if ev.verificada
        )
        total_contratos_acreditados = contratos_secop + contratos_alternativos

        politica = self._politica_vigente_para(hoy)
        if politica is None:
            _append_unique(
                motivos_pendientes,
                "Falta política versionada vigente para evaluar antigüedad, trayectoria y Tope Individual",
            )
        elif actual.antiguedad_rues_fecha:
            try:
                fecha_constitucion = date.fromisoformat(actual.antiguedad_rues_fecha)
                dias_antiguedad = (hoy - fecha_constitucion).days
                if dias_antiguedad < politica.umbral_antiguedad_dias:
                    _append_unique(
                        senales_riesgo,
                        f"Constitución reciente ({dias_antiguedad} días < umbral {politica.umbral_antiguedad_dias} días).",
                    )
            except ValueError:
                _append_unique(
                    senales_riesgo,
                    "Fecha de antigüedad RUES con formato no estándar; requiere Revisión Humana.",
                )

        if req.ciiu_incongruente:
            _append_unique(
                senales_riesgo,
                "Incompatibilidad entre actividad económica (CIIU) y objeto del gasto.",
            )
        if req.posible_conflicto_interes:
            _append_unique(
                senales_riesgo,
                "Posible conflicto de interés reportado; requiere Revisión Humana.",
            )

        for senal in senales_riesgo:
            _append_unique(motivos_pendientes, senal)

        estado_validacion: EstadoValidacion
        bloquea_asignacion: bool
        tope_individual_cop: int | None = actual.tope_individual_cop
        politica_version_aplicada: str | None = actual.politica_version_aplicada

        if falla_fuente or politica is None or senales_riesgo:
            estado_validacion = "PENDIENTE DE REVISIÓN HUMANA"
            bloquea_asignacion = True
        else:
            politica_version_aplicada = politica.version
            if req.inscripcion_tardia:
                estado_validacion = "VALIDADO CON TOPE REDUCIDO"
                tope_individual_cop = politica.tope_inscripcion_tardia_cop
            elif total_contratos_acreditados < politica.minimo_contratos_acreditados:
                estado_validacion = "VALIDADO CON TOPE REDUCIDO"
                tope_individual_cop = politica.tope_trayectoria_limitada_cop
            else:
                estado_validacion = "VALIDADO"
                tope_individual_cop = None
            bloquea_asignacion = False

        entrada = self._bitacora.registrar(
            fecha=fecha_hoy,
            tipo_evento="EVALUACION_TRAYECTORIA_Y_SENALES",
            responsable=responsable,
            validacion_id=validacion_id,
            resumen=(
                f"Evaluación de trayectoria y señales: contratos_secop={contratos_secop}, "
                f"contratos_alternativos={contratos_alternativos}, "
                f"politica={politica_version_aplicada or 'SIN_POLITICA'}, "
                f"senales={len(senales_riesgo)}, estado_validacion={estado_validacion}, "
                f"tope_individual_cop={tope_individual_cop}."
            ),
            evidencia_ref=politica_version_aplicada or "SIN_POLITICA_VIGENTE",
        )

        actualizada = self._con_margen_actualizado(
            actual.model_copy(
                update={
                    "estado_validacion": estado_validacion,
                    "bloquea_asignacion": bloquea_asignacion,
                    "autoriza_operacion": False,
                    "motivos_pendientes": motivos_pendientes,
                    "consultas_legales": [*actual.consultas_legales, *consultas_nuevas],
                    "politica_version_aplicada": politica_version_aplicada,
                    "tope_individual_cop": tope_individual_cop,
                    "senales_riesgo_pendientes": senales_riesgo,
                    "evidencia_experiencia_registrada": list(req.evidencia_alternativa),
                    "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
                }
            )
        )
        self._validaciones[validacion_id] = actualizada
        return actualizada

    def resolver_revision_humana(
        self,
        validacion_id: str,
        req: ResolverRevisionHumanaRequest,
    ) -> ValidacionProveedorDTO:
        actual = self._validaciones.get(validacion_id)
        if actual is None:
            raise KeyError(f"Validación '{validacion_id}' no encontrada.")

        responsable = req.responsable.strip()
        motivo = req.motivo.strip()
        evidencia_ref = req.evidencia_ref.strip()
        if not responsable:
            raise ValueError("El responsable de la Revisión Humana es obligatorio.")
        if not motivo:
            raise ValueError("El motivo de la Revisión Humana es obligatorio.")
        if not evidencia_ref:
            raise ValueError("La referencia de evidencia oficial ('evidencia_ref') es obligatoria.")

        hoy = self._today()
        fecha_resolucion = req.fecha.strip() if req.fecha and req.fecha.strip() else hoy.isoformat()

        tope_individual_cop = actual.tope_individual_cop
        politica_version_aplicada = actual.politica_version_aplicada
        motivos_pendientes: list[str]
        senales_riesgo_pendientes: list[str]
        bloquea_asignacion: bool
        nuevo_estado: EstadoValidacion

        if req.decision in ("VALIDADO", "VALIDADO CON TOPE REDUCIDO"):
            if actual.estado_regimen != "DEFINIDO":
                raise ValueError(
                    "No se puede habilitar un proveedor sin Régimen Contractual DEFINIDO."
                )
            if actual.bloqueo_duro_legal:
                raise ValueError(
                    "No se puede habilitar un proveedor con Bloqueo Duro legal confirmado."
                )
            if not actual.verificacion_legal_limpia:
                raise ValueError(
                    "No se puede habilitar un proveedor sin verificación legal limpia."
                )
            consultas_no_resueltas = [
                c
                for c in actual.consultas_legales
                if c.resultado in {"FALLA_FUENTE", "NO_ENCONTRADO", "IDENTIDAD_AMBIGUA"}
            ]
            if consultas_no_resueltas and not evidencia_ref:
                raise ValueError(
                    "Subsisten consultas con falla o ambigüedad sin evidencia oficial explícita."
                )

            politica = self._politica_vigente_para(hoy)
            if req.decision == "VALIDADO CON TOPE REDUCIDO":
                if politica is None:
                    raise ValueError(
                        "No existe política versionada vigente para fijar Tope Individual reducido."
                    )
                if req.criterio_tope_reducido is None:
                    raise ValueError(
                        "Se requiere 'criterio_tope_reducido' para VALIDADO CON TOPE REDUCIDO."
                    )
                politica_version_aplicada = politica.version
                tope_individual_cop = (
                    politica.tope_inscripcion_tardia_cop
                    if req.criterio_tope_reducido == "INSCRIPCION_TARDIA"
                    else politica.tope_trayectoria_limitada_cop
                )
            else:
                if politica is not None and politica_version_aplicada is None:
                    politica_version_aplicada = politica.version
                tope_individual_cop = None

            nuevo_estado = req.decision
            bloquea_asignacion = False
            motivos_pendientes = []
            senales_riesgo_pendientes = []
        else:
            if not req.confirmar_inhabilidad_o_falsedad:
                raise ValueError(
                    "Rechazar un proveedor requiere 'confirmar_inhabilidad_o_falsedad=True'."
                )
            nuevo_estado = "RECHAZADO"
            bloquea_asignacion = True
            motivos_pendientes = list(actual.motivos_pendientes)
            _append_unique(
                motivos_pendientes,
                f"Rechazado en Revisión Humana: {motivo} (evidencia: {evidencia_ref}).",
            )
            senales_riesgo_pendientes = list(actual.senales_riesgo_pendientes)

        registro = ResolucionHumanaRegistroDTO(
            etapa="REVISION_HUMANA_VALIDACION",
            estado_previo=actual.estado_validacion,
            regimen_previo=actual.regimen_aplicable,
            nuevo_estado=nuevo_estado,
            regimen_nuevo=actual.regimen_aplicable,
            responsable=responsable,
            motivo=motivo,
            evidencia_ref=evidencia_ref,
            fecha=fecha_resolucion,
        )

        entrada = self._bitacora.registrar(
            fecha=fecha_resolucion,
            tipo_evento="RESOLUCION_HUMANA_VALIDACION",
            responsable=responsable,
            validacion_id=validacion_id,
            resumen=(
                f"Revisión Humana: {actual.estado_validacion} -> {nuevo_estado}. "
                f"Motivo: {motivo}. Tope: {tope_individual_cop}."
            ),
            evidencia_ref=evidencia_ref,
        )

        actualizada = self._con_margen_actualizado(
            actual.model_copy(
                update={
                    "estado_validacion": nuevo_estado,
                    "bloquea_asignacion": bloquea_asignacion,
                    "autoriza_operacion": False,
                    "motivos_pendientes": motivos_pendientes,
                    "senales_riesgo_pendientes": senales_riesgo_pendientes,
                    "politica_version_aplicada": politica_version_aplicada,
                    "tope_individual_cop": tope_individual_cop,
                    "historial_resoluciones": [*actual.historial_resoluciones, registro],
                    "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
                }
            )
        )
        self._validaciones[validacion_id] = actualizada
        return actualizada

    def obtener_validacion(self, validacion_id: str) -> ValidacionProveedorDTO | None:
        validacion = self._validaciones.get(validacion_id)
        if validacion is None:
            return None
        return self._con_margen_actualizado(validacion)

    def obtener_bitacora(self) -> list[BitacoraEntradaDTO]:
        return self._bitacora.entradas()

    def verificar_integridad_bitacora(self) -> bool:
        return self._bitacora.verificar_integridad()
