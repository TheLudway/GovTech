from __future__ import annotations

from collections.abc import Callable
from datetime import date
from uuid import uuid4

from govtech_api.bitacora import BitacoraAuditable, BitacoraEntradaDTO
from govtech_api.control_previo_schemas import (
    ContextoOperacionDTO,
    CrearValidacionRequest,
    EstadoRegimen,
    ModalidadContratacion,
    RegimenContractual,
    ResolucionHumanaRegistroDTO,
    ResolverRegimenRequest,
    ValidacionProveedorDTO,
)
from govtech_api.croma_gateway import CromaGateway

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

    def obtener_validacion(self, validacion_id: str) -> ValidacionProveedorDTO | None:
        return self._validaciones.get(validacion_id)

    def obtener_bitacora(self) -> list[BitacoraEntradaDTO]:
        return self._bitacora.entradas()

    def verificar_integridad_bitacora(self) -> bool:
        return self._bitacora.verificar_integridad()
