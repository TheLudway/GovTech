from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import cast

from pydantic import JsonValue

from govtech_api.asignaciones import AsignacionService
from govtech_api.bitacora import BitacoraAuditable
from govtech_api.cuadre_schemas import (
    CondicionCuadreDTO,
    CuadreDTO,
    ExcepcionCuadreDTO,
    RegistrarExcepcionCuadreRequest,
    RubroCuadreResumenDTO,
)
from govtech_api.facturas import FacturaService
from govtech_api.rubros import RubroService

_ESTADOS_FACTURA_CUENTAN = {"VALIDADA", "PENDIENTE_VERIFICACION"}


class ExcepcionCuadreRepository:
    """Persiste las excepciones de Cuadre Permanente en SQLite: no vive en memoria del proceso."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS excepciones_cuadre (asignacion_id TEXT PRIMARY KEY, datos TEXT NOT NULL)"
        )
        self._conn.commit()

    @classmethod
    def conectar(cls, db_path: str) -> ExcepcionCuadreRepository:
        """Abre (y crea si falta) la base SQLite en `db_path`, o una efímera con `:memory:`."""
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(db_path, check_same_thread=False))

    def guardar(self, excepcion: ExcepcionCuadreDTO) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO excepciones_cuadre (asignacion_id, datos) VALUES (?, ?)",
            (excepcion.asignacion_id, excepcion.model_dump_json()),
        )
        self._conn.commit()

    def obtener(self, asignacion_id: str) -> ExcepcionCuadreDTO | None:
        row = self._conn.execute(
            "SELECT datos FROM excepciones_cuadre WHERE asignacion_id = ?", (asignacion_id,)
        ).fetchone()
        return ExcepcionCuadreDTO.model_validate_json(row[0]) if row else None


class CuadreService:
    """Seam único de aplicación para el Cuadre Permanente: evalúa en vivo, por operación y por
    Rubro, las 4 condiciones (facturado≤asignado, asignado≤tope, recibido=facturado DIAN,
    autorizado≤recibido) y si se cumplen todas, habilita la Autorización de Giro."""

    def __init__(
        self,
        excepcion_repo: ExcepcionCuadreRepository,
        resolve_asignacion_service: Callable[[], AsignacionService],
        resolve_rubro_service: Callable[[], RubroService],
        resolve_factura_service: Callable[[], FacturaService],
        today: Callable[[], date] | None = None,
        bitacora: BitacoraAuditable | None = None,
    ) -> None:
        self._excepcion_repo = excepcion_repo
        self._resolve_asignacion_service = resolve_asignacion_service
        self._resolve_rubro_service = resolve_rubro_service
        self._resolve_factura_service = resolve_factura_service
        self._today = today or date.today
        # La Bitácora es única para toda la plataforma: create_app() inyecta la compartida.
        self._bitacora = bitacora if bitacora is not None else BitacoraAuditable()

    def evaluar_cuadre(self, asignacion_id: str) -> CuadreDTO:
        asignacion = self._resolve_asignacion_service().obtener_asignacion(asignacion_id)
        rubro = self._resolve_rubro_service().obtener_rubro(asignacion.emergencia_id, asignacion.rubro_codigo)
        facturas_service = self._resolve_factura_service()
        facturas = facturas_service.listar_facturas_asignacion(asignacion_id)
        constancias = facturas_service.listar_constancias_asignacion(asignacion_id)

        monto_asignado = asignacion.monto
        monto_facturado = sum(f.monto for f in facturas if f.estado in _ESTADOS_FACTURA_CUENTAN)
        monto_recibido = sum(c.monto_recibido_cop for c in constancias)
        monto_dian_confirmado = sum(f.monto for f in facturas if f.verificacion_dian.resultado == "CONFIRMADO")

        condiciones = [
            self._condicion_facturado_no_supera_asignado(monto_facturado, monto_asignado),
            self._condicion_asignado_respeta_tope(rubro.codigo, rubro.estado, rubro.exceso_cop),
            self._condicion_recibido_coincide_facturado_dian(monto_recibido, monto_dian_confirmado, monto_facturado),
            self._condicion_autorizado_no_supera_recibido(monto_asignado, monto_recibido),
        ]
        bloqueos = [c.nombre for c in condiciones if c.estado == "BLOQUEO_DURO"]
        alertas = [c.nombre for c in condiciones if c.estado == "ALERTA_PREVENTIVA"]
        excepcion = self._excepcion_repo.obtener(asignacion_id)
        # Un Bloqueo Duro nunca se levanta con una excepción; solo una Alerta Preventiva puede.
        autorizacion_habilitada = not bloqueos and (not alertas or excepcion is not None)

        self._bitacora.registrar(
            fecha=self._today().isoformat(),
            tipo_evento="CUADRE_EVALUADO",
            responsable="Sistema / Cuadre Permanente",
            resumen=(
                f"Cuadre de Asignación {asignacion_id}: "
                + (
                    "Autorización de Giro habilitada."
                    if autorizacion_habilitada
                    else f"bloqueos={bloqueos or '[]'}, alertas={alertas or '[]'}."
                )
            ),
            evidencia_ref=asignacion_id,
            origen="PLATAFORMA",
            emergencia_id=asignacion.emergencia_id,
            datos={
                "bloqueos_duros": cast("list[JsonValue]", bloqueos),
                "alertas_preventivas": cast("list[JsonValue]", alertas),
                "autorizacion_giro_habilitada": autorizacion_habilitada,
            },
        )
        return CuadreDTO(
            asignacion_id=asignacion_id,
            emergencia_id=asignacion.emergencia_id,
            rubro_codigo=asignacion.rubro_codigo,
            monto_asignado_cop=monto_asignado,
            monto_facturado_cop=monto_facturado,
            monto_recibido_cop=monto_recibido,
            condiciones=condiciones,
            bloqueos_duros=bloqueos,
            alertas_preventivas=alertas,
            excepcion=excepcion,
            autorizacion_giro_habilitada=autorizacion_habilitada,
        )

    def _condicion_facturado_no_supera_asignado(self, facturado: int, asignado: int) -> CondicionCuadreDTO:
        if facturado <= asignado:
            return CondicionCuadreDTO(
                nombre="facturado_no_supera_asignado",
                estado="CUMPLE",
                detalle=f"Lo facturado ({facturado} COP) no supera lo asignado ({asignado} COP).",
            )
        return CondicionCuadreDTO(
            nombre="facturado_no_supera_asignado",
            estado="BLOQUEO_DURO",
            detalle=f"Lo facturado ({facturado} COP) supera lo asignado ({asignado} COP).",
        )

    def _condicion_asignado_respeta_tope(self, rubro_codigo: str, estado_rubro: str, exceso_cop: int) -> CondicionCuadreDTO:
        if estado_rubro == "DENTRO_DEL_TOPE":
            return CondicionCuadreDTO(
                nombre="asignado_respeta_tope_rubro",
                estado="CUMPLE",
                detalle=f"El Rubro '{rubro_codigo}' está dentro de su Tope.",
            )
        return CondicionCuadreDTO(
            nombre="asignado_respeta_tope_rubro",
            estado="BLOQUEO_DURO",
            detalle=f"El Rubro '{rubro_codigo}' está SOBRE TOPE (exceso de {exceso_cop} COP).",
        )

    def _condicion_recibido_coincide_facturado_dian(
        self, recibido: int, dian_confirmado: int, facturado: int
    ) -> CondicionCuadreDTO:
        if facturado > 0 and recibido == dian_confirmado and dian_confirmado == facturado:
            return CondicionCuadreDTO(
                nombre="recibido_coincide_con_facturado_dian",
                estado="CUMPLE",
                detalle=f"Lo recibido ({recibido} COP) coincide con lo facturado validado ante la DIAN.",
            )
        return CondicionCuadreDTO(
            nombre="recibido_coincide_con_facturado_dian",
            estado="ALERTA_PREVENTIVA",
            detalle=(
                f"Lo recibido ({recibido} COP) no coincide aún con lo facturado validado ante la DIAN "
                f"({dian_confirmado} COP de {facturado} COP facturados)."
            ),
        )

    def _condicion_autorizado_no_supera_recibido(self, autorizado: int, recibido: int) -> CondicionCuadreDTO:
        if autorizado <= recibido:
            return CondicionCuadreDTO(
                nombre="autorizado_no_supera_recibido",
                estado="CUMPLE",
                detalle=f"Lo autorizado ({autorizado} COP) no supera lo recibido en terreno ({recibido} COP).",
            )
        return CondicionCuadreDTO(
            nombre="autorizado_no_supera_recibido",
            estado="ALERTA_PREVENTIVA",
            detalle=f"Lo autorizado ({autorizado} COP) supera lo recibido en terreno ({recibido} COP) hasta ahora.",
        )

    def evaluar_cuadre_rubro(self, emergencia_id: str, rubro_codigo: str) -> RubroCuadreResumenDTO:
        asignaciones = self._resolve_asignacion_service().listar_asignaciones_rubro(emergencia_id, rubro_codigo)
        cuadres = [self.evaluar_cuadre(a.asignacion_id) for a in asignaciones if a.estado == "APROBADA"]
        return RubroCuadreResumenDTO(
            emergencia_id=emergencia_id,
            rubro_codigo=rubro_codigo.strip().upper(),
            total_operaciones=len(cuadres),
            operaciones_en_regla=sum(1 for c in cuadres if c.autorizacion_giro_habilitada),
            operaciones_con_alerta=sum(1 for c in cuadres if c.alertas_preventivas and not c.bloqueos_duros),
            operaciones_bloqueadas=sum(1 for c in cuadres if c.bloqueos_duros),
            cuadres=cuadres,
        )

    def registrar_excepcion(
        self, asignacion_id: str, req: RegistrarExcepcionCuadreRequest
    ) -> ExcepcionCuadreDTO:
        cuadre_actual = self.evaluar_cuadre(asignacion_id)
        if cuadre_actual.bloqueos_duros:
            raise ValueError(
                "No se puede registrar una excepción mientras existan Bloqueos Duros "
                f"({cuadre_actual.bloqueos_duros}): corrija primero."
            )
        if not cuadre_actual.alertas_preventivas:
            raise ValueError(f"La Asignación '{asignacion_id}' no tiene Alertas Preventivas pendientes.")

        fecha = self._today().isoformat()
        actor_responsable = req.actor_responsable.strip()
        coordinador_responsable = req.coordinador_responsable.strip()
        justificacion = req.justificacion.strip()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="EXCEPCION_CUADRE_REGISTRADA",
            responsable=coordinador_responsable,
            resumen=(
                f"Excepción de Cuadre para Asignación {asignacion_id}: {justificacion}. "
                f"Aprobada por el Actor ({actor_responsable}) y el Coordinador ({coordinador_responsable})."
            ),
            evidencia_ref=asignacion_id,
            origen="PLATAFORMA",
            emergencia_id=cuadre_actual.emergencia_id,
            motivo=justificacion,
        )
        excepcion = ExcepcionCuadreDTO(
            asignacion_id=asignacion_id,
            justificacion=justificacion,
            actor_responsable=actor_responsable,
            coordinador_responsable=coordinador_responsable,
            fecha=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._excepcion_repo.guardar(excepcion)
        return excepcion
