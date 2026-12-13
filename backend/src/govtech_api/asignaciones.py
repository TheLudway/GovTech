from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path
from uuid import uuid4

from govtech_api.actores import ActorService
from govtech_api.asignaciones_schemas import (
    AsignacionDTO,
    CancelarAsignacionRequest,
    SolicitarAsignacionRequest,
)
from govtech_api.bitacora import BitacoraAuditable
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import RegistrarAsignacionProveedorRequest
from govtech_api.rubros import RubroService
from govtech_api.rubros_schemas import SugerenciaReasignacionDTO

_ESTADOS_VALIDACION_APTOS = {"VALIDADO", "VALIDADO CON TOPE REDUCIDO"}


class CupoInsuficienteError(ValueError):
    """La Asignación se bloquea porque el Rubro no tiene Cupo Disponible suficiente.

    Lleva las sugerencias de reasignación como atributo: la ruta las adjunta a la respuesta 422
    en vez de perderlas en el mensaje de texto plano que usa el resto de errores de dominio.
    """

    def __init__(
        self,
        mensaje: str,
        *,
        rubro_codigo: str,
        monto_solicitado: int,
        cupo_disponible_cop: int,
        sugerencias_reasignacion: list[SugerenciaReasignacionDTO],
    ) -> None:
        super().__init__(mensaje)
        self.rubro_codigo = rubro_codigo
        self.monto_solicitado = monto_solicitado
        self.cupo_disponible_cop = cupo_disponible_cop
        self.sugerencias_reasignacion = sugerencias_reasignacion

    def to_detail(self) -> dict[str, object]:
        """`api_errors.ejecutar_servicio()` usa esto en vez de aplanar el error a texto plano."""
        return {
            "mensaje": str(self),
            "rubro_codigo": self.rubro_codigo,
            "monto_solicitado": self.monto_solicitado,
            "cupo_disponible_cop": self.cupo_disponible_cop,
            "sugerencias_reasignacion": [s.model_dump() for s in self.sugerencias_reasignacion],
        }


class AsignacionRepository:
    """Persiste Asignaciones en SQLite: no vive en memoria del proceso."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS asignaciones (asignacion_id TEXT PRIMARY KEY, datos TEXT NOT NULL)"
        )
        self._conn.commit()

    @classmethod
    def conectar(cls, db_path: str) -> AsignacionRepository:
        """Abre (y crea si falta) la base SQLite en `db_path`, o una efímera con `:memory:`."""
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(db_path, check_same_thread=False))

    def guardar(self, asignacion: AsignacionDTO) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO asignaciones (asignacion_id, datos) VALUES (?, ?)",
            (asignacion.asignacion_id, asignacion.model_dump_json()),
        )
        self._conn.commit()

    def obtener(self, asignacion_id: str) -> AsignacionDTO | None:
        row = self._conn.execute(
            "SELECT datos FROM asignaciones WHERE asignacion_id = ?", (asignacion_id,)
        ).fetchone()
        return AsignacionDTO.model_validate_json(row[0]) if row else None

    def listar_rubro(self, emergencia_id: str, rubro_codigo: str) -> list[AsignacionDTO]:
        rows = self._conn.execute("SELECT datos FROM asignaciones").fetchall()
        todas = (AsignacionDTO.model_validate_json(row[0]) for row in rows)
        return [a for a in todas if a.emergencia_id == emergencia_id and a.rubro_codigo == rubro_codigo]


class AsignacionService:
    """Seam único de aplicación para la Asignación con cupo: verifica Saldo del Actor, Validación
    del Proveedor, Cupo del Rubro y Tope Individual, en ese orden, antes de aprobar (Bloqueo Duro)."""

    def __init__(
        self,
        repo: AsignacionRepository,
        resolve_actor_service: Callable[[], ActorService],
        resolve_rubro_service: Callable[[], RubroService],
        resolve_control_previo_service: Callable[[], ControlPrevioService],
        today: Callable[[], date] | None = None,
        bitacora: BitacoraAuditable | None = None,
    ) -> None:
        self._repo = repo
        self._resolve_actor_service = resolve_actor_service
        self._resolve_rubro_service = resolve_rubro_service
        self._resolve_control_previo_service = resolve_control_previo_service
        self._today = today or date.today
        # La Bitácora es única para toda la plataforma: create_app() inyecta la compartida.
        self._bitacora = bitacora if bitacora is not None else BitacoraAuditable()

    def obtener_asignacion(self, asignacion_id: str) -> AsignacionDTO:
        asignacion = self._repo.obtener(asignacion_id)
        if asignacion is None:
            raise KeyError(f"Asignación '{asignacion_id}' no encontrada.")
        return asignacion

    def listar_asignaciones_rubro(self, emergencia_id: str, rubro_codigo: str) -> list[AsignacionDTO]:
        return self._repo.listar_rubro(emergencia_id, rubro_codigo.strip().upper())

    def solicitar_asignacion(self, req: SolicitarAsignacionRequest) -> AsignacionDTO:
        emergencia_id = req.emergencia_id.strip()
        monto = req.monto
        responsable = req.responsable.strip()

        actores = self._resolve_actor_service()
        rubros = self._resolve_rubro_service()
        control_previo = self._resolve_control_previo_service()

        # 1. Saldo Disponible del Actor.
        saldo = actores.obtener_saldo_disponible(req.actor_id)
        if monto > saldo.saldo_disponible_cop:
            raise ValueError(
                f"El Actor '{req.actor_id}' no tiene Saldo Disponible suficiente: disponible "
                f"{saldo.saldo_disponible_cop} COP, solicitado {monto} COP."
            )

        # 2. Estado de Validación del Proveedor para este gasto.
        validacion = control_previo.obtener_validacion(req.validacion_id)
        if validacion is None:
            raise KeyError(f"Validación '{req.validacion_id}' no encontrada.")
        if validacion.contexto.emergencia_id != emergencia_id:
            raise ValueError(
                f"La validación '{req.validacion_id}' corresponde a la Emergencia "
                f"'{validacion.contexto.emergencia_id}', no a '{emergencia_id}'."
            )
        if validacion.estado_validacion not in _ESTADOS_VALIDACION_APTOS:
            raise ValueError(
                f"El Proveedor no está habilitado para este gasto: Estado de Validación "
                f"'{validacion.estado_validacion}' (se requiere VALIDADO o VALIDADO CON TOPE REDUCIDO)."
            )

        # 3. Cupo Disponible del Rubro.
        rubro = rubros.obtener_rubro(emergencia_id, req.rubro_codigo)
        if monto > rubro.cupo_disponible_cop:
            sugerencias = rubros.sugerir_reasignacion(emergencia_id, rubro.codigo, monto - rubro.cupo_disponible_cop)
            raise CupoInsuficienteError(
                f"El Rubro '{rubro.codigo}' no tiene Cupo Disponible suficiente: disponible "
                f"{rubro.cupo_disponible_cop} COP, solicitado {monto} COP.",
                rubro_codigo=rubro.codigo,
                monto_solicitado=monto,
                cupo_disponible_cop=rubro.cupo_disponible_cop,
                sugerencias_reasignacion=sugerencias,
            )

        # 4. Tope Individual del Proveedor.
        if (
            validacion.tope_individual_cop is not None
            and validacion.margen_individual_disponible_cop is not None
            and monto > validacion.margen_individual_disponible_cop
        ):
            raise ValueError(
                f"La Asignación supera el Tope Individual del Proveedor: margen disponible "
                f"{validacion.margen_individual_disponible_cop} COP, solicitado {monto} COP."
            )

        # Las cuatro verificaciones pasaron: aprobar y descontar de inmediato.
        actores.reservar_saldo(req.actor_id, monto)
        rubros.ajustar_asignado(emergencia_id, rubro.codigo, monto)
        control_previo.registrar_asignacion_acumulada_emergencia(
            RegistrarAsignacionProveedorRequest(
                emergencia_id=emergencia_id,
                proveedor_documento=validacion.proveedor_documento,
                monto_cop=monto,
                responsable=responsable,
            )
        )

        asignacion_id = f"ASG-{uuid4().hex[:10].upper()}"
        fecha = self._today().isoformat()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="ASIGNACION_APROBADA",
            responsable=responsable,
            resumen=(
                f"Asignación {asignacion_id} aprobada: {monto} COP del Actor {req.actor_id} al "
                f"Proveedor {validacion.proveedor_documento} en Rubro {rubro.codigo}, municipio "
                f"{req.municipio.strip()}."
            ),
            evidencia_ref=req.validacion_id,
            origen="PLATAFORMA",
            emergencia_id=emergencia_id,
            datos={
                "asignacion_id": asignacion_id,
                "actor_id": req.actor_id,
                "rubro_codigo": rubro.codigo,
                "monto": monto,
            },
        )
        asignacion = AsignacionDTO(
            asignacion_id=asignacion_id,
            emergencia_id=emergencia_id,
            actor_id=req.actor_id,
            proveedor_documento=validacion.proveedor_documento,
            validacion_id=req.validacion_id,
            rubro_codigo=rubro.codigo,
            municipio=req.municipio.strip(),
            monto=monto,
            proposito=req.proposito.strip(),
            estado="APROBADA",
            aprobada_por=responsable,
            fecha_aprobacion=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar(asignacion)
        return asignacion

    def cancelar_asignacion(self, asignacion_id: str, req: CancelarAsignacionRequest) -> AsignacionDTO:
        actual = self.obtener_asignacion(asignacion_id)
        if actual.estado != "APROBADA":
            raise ValueError(f"La Asignación '{asignacion_id}' ya está en estado final ({actual.estado}).")

        # Sin Factura ni Constancia de Recibido todavía (#28), toda la Asignación está sin facturar
        # ni recibir: la cancelación libera el monto completo, conservando los registros previos.
        self._resolve_actor_service().liberar_saldo(actual.actor_id, actual.monto)
        self._resolve_rubro_service().ajustar_asignado(actual.emergencia_id, actual.rubro_codigo, -actual.monto)

        fecha = self._today().isoformat()
        motivo = req.motivo.strip()
        responsable = req.responsable.strip()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="ASIGNACION_CANCELADA",
            responsable=responsable,
            resumen=f"Asignación {asignacion_id} cancelada: libera {actual.monto} COP. Motivo: {motivo}.",
            evidencia_ref=asignacion_id,
            origen="PLATAFORMA",
            emergencia_id=actual.emergencia_id,
            motivo=motivo,
        )
        actualizada = actual.model_copy(
            update={
                "estado": "CANCELADA",
                "cancelada_por": responsable,
                "fecha_cancelacion": fecha,
                "motivo_cancelacion": motivo,
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._repo.guardar(actualizada)
        return actualizada
