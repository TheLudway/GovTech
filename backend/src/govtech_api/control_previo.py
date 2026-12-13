from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date
from typing import Any
from uuid import uuid4

from govtech_api.bitacora import BitacoraAuditable, BitacoraEntradaDTO
from govtech_api.control_previo_schemas import (
    ContextoOperacionDTO,
    CrearValidacionRequest,
    EstadoRegimen,
    EstadoValidacion,
    InhabilidadLegalInputDTO,
    ModalidadContratacion,
    RegimenContractual,
    RegistroConsultaLegalDTO,
    ResolucionHumanaRegistroDTO,
    ResolverRegimenRequest,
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

    def obtener_validacion(self, validacion_id: str) -> ValidacionProveedorDTO | None:
        return self._validaciones.get(validacion_id)

    def obtener_bitacora(self) -> list[BitacoraEntradaDTO]:
        return self._bitacora.entradas()

    def verificar_integridad_bitacora(self) -> bool:
        return self._bitacora.verificar_integridad()
