from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

from pydantic import BaseModel

from govtech_api.actores_schemas import (
    ActorDTO,
    AprobarCompromisoRequest,
    BolsaTotalDTO,
    CargarCompromisoRequest,
    CompromisoPresupuestalDTO,
    EstadoCompromiso,
    RechazarCompromisoRequest,
    RegistrarActorRequest,
    RegistrarTasaCambioRequest,
    SaldoActorDTO,
)
from govtech_api.bitacora import BitacoraAuditable

_ESTADOS_FINALES: frozenset[EstadoCompromiso] = frozenset({"VERIFICADO", "RECHAZADO"})

_ModeloDTO = TypeVar("_ModeloDTO", bound=BaseModel)


class ActorRepository:
    """Persiste Actores y Compromisos Presupuestales en SQLite: no vive en memoria del proceso."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS actores (actor_id TEXT PRIMARY KEY, datos TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS compromisos ("
            "compromiso_id TEXT PRIMARY KEY, actor_id TEXT NOT NULL, datos TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS reservas (actor_id TEXT PRIMARY KEY, monto_cop INTEGER NOT NULL)"
        )
        self._conn.commit()

    @classmethod
    def conectar(cls, db_path: str) -> ActorRepository:
        """Abre (y crea si falta) la base SQLite en `db_path`, o una efímera con `:memory:`."""
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(db_path, check_same_thread=False))

    def _guardar(self, tabla: str, columnas: tuple[str, ...], valores: tuple[str | int, ...]) -> None:
        marcadores = ", ".join("?" for _ in valores)
        self._conn.execute(
            f"INSERT OR REPLACE INTO {tabla} ({', '.join(columnas)}) VALUES ({marcadores})",
            valores,
        )
        self._conn.commit()

    def _obtener(
        self, tabla: str, columna_id: str, id_valor: str, modelo: type[_ModeloDTO]
    ) -> _ModeloDTO | None:
        row = self._conn.execute(
            f"SELECT datos FROM {tabla} WHERE {columna_id} = ?", (id_valor,)
        ).fetchone()
        return modelo.model_validate_json(row[0]) if row else None

    def guardar_actor(self, actor: ActorDTO) -> None:
        self._guardar("actores", ("actor_id", "datos"), (actor.actor_id, actor.model_dump_json()))

    def obtener_actor(self, actor_id: str) -> ActorDTO | None:
        return self._obtener("actores", "actor_id", actor_id, ActorDTO)

    def guardar_compromiso(self, compromiso: CompromisoPresupuestalDTO) -> None:
        self._guardar(
            "compromisos",
            ("compromiso_id", "actor_id", "datos"),
            (compromiso.compromiso_id, compromiso.actor_id, compromiso.model_dump_json()),
        )

    def obtener_compromiso(self, compromiso_id: str) -> CompromisoPresupuestalDTO | None:
        return self._obtener(
            "compromisos", "compromiso_id", compromiso_id, CompromisoPresupuestalDTO
        )

    def listar_compromisos_actor(self, actor_id: str) -> list[CompromisoPresupuestalDTO]:
        rows = self._conn.execute(
            "SELECT datos FROM compromisos WHERE actor_id = ?", (actor_id,)
        ).fetchall()
        return [CompromisoPresupuestalDTO.model_validate_json(row[0]) for row in rows]

    def listar_compromisos_emergencia(self, emergencia_id: str) -> list[CompromisoPresupuestalDTO]:
        # Filtra en Python: el volumen esperado por Emergencia no justifica una columna/índice aparte.
        rows = self._conn.execute("SELECT datos FROM compromisos").fetchall()
        todos = (CompromisoPresupuestalDTO.model_validate_json(row[0]) for row in rows)
        return [c for c in todos if c.emergencia_id == emergencia_id]

    def obtener_reserva(self, actor_id: str) -> int:
        row = self._conn.execute(
            "SELECT monto_cop FROM reservas WHERE actor_id = ?", (actor_id,)
        ).fetchone()
        return int(row[0]) if row else 0

    def ajustar_reserva(self, actor_id: str, delta_cop: int) -> int:
        """Suma `delta_cop` (puede ser negativo) a la reserva activa del Actor; nunca baja de 0."""
        nuevo = max(0, self.obtener_reserva(actor_id) + delta_cop)
        self._guardar("reservas", ("actor_id", "monto_cop"), (actor_id, nuevo))
        return nuevo


class ActorService:
    """Seam único de aplicación para Actores, sus Compromisos Presupuestales y su Bitácora."""

    def __init__(
        self,
        repo: ActorRepository,
        today: Callable[[], date] | None = None,
        bitacora: BitacoraAuditable | None = None,
    ) -> None:
        self._repo = repo
        self._today = today or date.today
        # La Bitácora es única para toda la plataforma: create_app() inyecta la compartida.
        self._bitacora = bitacora if bitacora is not None else BitacoraAuditable()

    def registrar_actor(self, req: RegistrarActorRequest) -> ActorDTO:
        actor_id = f"ACT-{uuid4().hex[:10].upper()}"
        emergencia_id = req.emergencia_id.strip()
        fecha = self._today().isoformat()

        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="ACTOR_REGISTRADO",
            responsable=req.responsable.strip(),
            resumen=f"Alta de Actor {req.nombre.strip()} ({req.tipo}) en la Emergencia {emergencia_id}.",
            evidencia_ref=req.identificador.strip(),
            origen="PLATAFORMA",
            emergencia_id=emergencia_id,
            datos={"actor_id": actor_id, "tipo": req.tipo},
        )
        actor = ActorDTO(
            actor_id=actor_id,
            emergencia_id=emergencia_id,
            nombre=req.nombre.strip(),
            tipo=req.tipo,
            identificador=req.identificador.strip(),
            perfil_institucional=req.perfil_institucional.strip(),
            registrado_por=req.responsable.strip(),
            fecha_registro=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar_actor(actor)
        return actor

    def obtener_actor(self, actor_id: str) -> ActorDTO:
        actor = self._repo.obtener_actor(actor_id)
        if actor is None:
            raise KeyError(f"Actor '{actor_id}' no encontrado.")
        return actor

    def cargar_compromiso(
        self, actor_id: str, req: CargarCompromisoRequest
    ) -> CompromisoPresupuestalDTO:
        actor = self._repo.obtener_actor(actor_id)
        if actor is None:
            raise KeyError(f"Actor '{actor_id}' no encontrado.")

        moneda = req.moneda.strip().upper()
        tasa_cambio = req.tasa_cambio
        fuente_tasa = (req.fuente_tasa or "").strip() or None
        fecha_tasa = (req.fecha_tasa or "").strip() or None
        equivalente_cop: int | None
        estado: EstadoCompromiso

        if moneda == "COP":
            equivalente_cop = req.monto
            tasa_cambio = None
            fuente_tasa = None
            fecha_tasa = None
            estado = "PENDIENTE_APROBACION"
        elif tasa_cambio is not None and fuente_tasa and fecha_tasa:
            equivalente_cop = round(req.monto * tasa_cambio)
            estado = "PENDIENTE_APROBACION"
        else:
            # Sin tasa oficial publicada, el aporte queda pendiente (ADR-0006): nunca se inventa un
            # equivalente en COP.
            equivalente_cop = None
            tasa_cambio = None
            fuente_tasa = None
            fecha_tasa = None
            estado = "PENDIENTE_TASA"

        compromiso_id = f"CP-{uuid4().hex[:10].upper()}"
        fecha = self._today().isoformat()
        resumen_equivalente = f"{equivalente_cop} COP" if equivalente_cop is not None else "PENDIENTE de tasa"
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="COMPROMISO_CARGADO",
            responsable=req.cargado_por.strip(),
            resumen=(
                f"Compromiso Presupuestal cargado para Actor {actor_id} por "
                f"{req.monto} {moneda} (equivalente {resumen_equivalente})."
            ),
            evidencia_ref=req.documento_soporte.referencia,
            origen="PLATAFORMA",
            emergencia_id=actor.emergencia_id,
            datos={"compromiso_id": compromiso_id, "estado": estado},
        )
        compromiso = CompromisoPresupuestalDTO(
            compromiso_id=compromiso_id,
            actor_id=actor_id,
            emergencia_id=actor.emergencia_id,
            monto_original=req.monto,
            moneda_original=moneda,
            tasa_cambio=tasa_cambio,
            fuente_tasa=fuente_tasa,
            fecha_tasa=fecha_tasa,
            equivalente_cop=equivalente_cop,
            documento_soporte=req.documento_soporte,
            estado=estado,
            cargado_por=req.cargado_por.strip(),
            fecha_carga=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar_compromiso(compromiso)
        return compromiso

    def obtener_compromiso(self, compromiso_id: str) -> CompromisoPresupuestalDTO:
        compromiso = self._repo.obtener_compromiso(compromiso_id)
        if compromiso is None:
            raise KeyError(f"Compromiso '{compromiso_id}' no encontrado.")
        return compromiso

    def listar_compromisos_actor(self, actor_id: str) -> list[CompromisoPresupuestalDTO]:
        if self._repo.obtener_actor(actor_id) is None:
            raise KeyError(f"Actor '{actor_id}' no encontrado.")
        return self._repo.listar_compromisos_actor(actor_id)

    def registrar_tasa_cambio(
        self, compromiso_id: str, req: RegistrarTasaCambioRequest
    ) -> CompromisoPresupuestalDTO:
        actual = self.obtener_compromiso(compromiso_id)
        if actual.estado != "PENDIENTE_TASA":
            raise ValueError(
                f"El compromiso '{compromiso_id}' no está pendiente de tasa "
                f"(estado actual: {actual.estado})."
            )

        equivalente_cop = round(actual.monto_original * req.tasa_cambio)
        fecha = self._today().isoformat()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="COMPROMISO_TASA_REGISTRADA",
            responsable=req.responsable.strip(),
            resumen=(
                f"Tasa de cambio registrada para compromiso {compromiso_id}: "
                f"{req.tasa_cambio} ({req.fuente_tasa.strip()}), equivalente {equivalente_cop} COP."
            ),
            evidencia_ref=req.fuente_tasa.strip(),
            origen="PLATAFORMA",
            emergencia_id=actual.emergencia_id,
        )
        actualizado = actual.model_copy(
            update={
                "tasa_cambio": req.tasa_cambio,
                "fuente_tasa": req.fuente_tasa.strip(),
                "fecha_tasa": req.fecha_tasa.strip(),
                "equivalente_cop": equivalente_cop,
                "estado": "PENDIENTE_APROBACION",
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._repo.guardar_compromiso(actualizado)
        return actualizado

    def aprobar_compromiso(
        self, compromiso_id: str, req: AprobarCompromisoRequest
    ) -> CompromisoPresupuestalDTO:
        actual = self.obtener_compromiso(compromiso_id)
        if actual.estado == "PENDIENTE_TASA":
            raise ValueError(
                f"El compromiso '{compromiso_id}' no tiene una tasa de cambio registrada; "
                "no puede aprobarse sin inventar un equivalente en COP."
            )
        if actual.estado != "PENDIENTE_APROBACION":
            raise ValueError(
                f"El compromiso '{compromiso_id}' no está pendiente de aprobación "
                f"(estado actual: {actual.estado})."
            )

        aprobado_por = req.aprobado_por.strip()
        if aprobado_por == actual.cargado_por:
            raise ValueError(
                "El Compromiso Presupuestal solo puede aprobarlo un usuario distinto de quien "
                "lo cargó (ADR-0005)."
            )

        fecha = self._today().isoformat()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="COMPROMISO_APROBADO",
            responsable=aprobado_por,
            resumen=(
                f"Compromiso Presupuestal {compromiso_id} aprobado por {aprobado_por}; "
                f"incrementa la Bolsa Total en {actual.equivalente_cop} COP."
            ),
            evidencia_ref=actual.documento_soporte.referencia,
            origen="PLATAFORMA",
            emergencia_id=actual.emergencia_id,
        )
        actualizado = actual.model_copy(
            update={
                "estado": "VERIFICADO",
                "aprobado_por": aprobado_por,
                "fecha_aprobacion": fecha,
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._repo.guardar_compromiso(actualizado)
        return actualizado

    def rechazar_compromiso(
        self, compromiso_id: str, req: RechazarCompromisoRequest
    ) -> CompromisoPresupuestalDTO:
        actual = self.obtener_compromiso(compromiso_id)
        if actual.estado in _ESTADOS_FINALES:
            raise ValueError(
                f"El compromiso '{compromiso_id}' ya está en estado final ({actual.estado})."
            )

        fecha = self._today().isoformat()
        motivo = req.motivo.strip()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="COMPROMISO_RECHAZADO",
            responsable=req.responsable.strip(),
            resumen=f"Compromiso Presupuestal {compromiso_id} rechazado: {motivo}.",
            evidencia_ref=actual.documento_soporte.referencia,
            origen="PLATAFORMA",
            emergencia_id=actual.emergencia_id,
            motivo=motivo,
        )
        actualizado = actual.model_copy(
            update={
                "estado": "RECHAZADO",
                "motivo_rechazo": motivo,
                "bitacora_seqs": [*actual.bitacora_seqs, entrada.seq],
            }
        )
        self._repo.guardar_compromiso(actualizado)
        return actualizado

    def obtener_saldo_disponible(self, actor_id: str) -> SaldoActorDTO:
        if self._repo.obtener_actor(actor_id) is None:
            raise KeyError(f"Actor '{actor_id}' no encontrado.")
        verificados = sum(
            c.equivalente_cop or 0
            for c in self._repo.listar_compromisos_actor(actor_id)
            if c.estado == "VERIFICADO"
        )
        # Saldo Disponible = compromisos verificados − reservas activas (ADR-0003). Las reservas
        # las mueve una Asignación (#27) al aprobarse o cancelarse; aquí solo se lee lo persistido.
        reservas = self._repo.obtener_reserva(actor_id)
        return SaldoActorDTO(
            actor_id=actor_id,
            compromisos_verificados_cop=verificados,
            reservas_activas_cop=reservas,
            saldo_disponible_cop=verificados - reservas,
        )

    def reservar_saldo(self, actor_id: str, monto: int) -> SaldoActorDTO:
        """Reserva `monto` del Saldo Disponible del Actor para una Asignación (#27)."""
        if monto <= 0:
            raise ValueError("El monto a reservar debe ser mayor que 0.")
        saldo = self.obtener_saldo_disponible(actor_id)
        if monto > saldo.saldo_disponible_cop:
            raise ValueError(
                f"El Actor '{actor_id}' no tiene Saldo Disponible suficiente: disponible "
                f"{saldo.saldo_disponible_cop} COP, solicitado {monto} COP."
            )
        self._repo.ajustar_reserva(actor_id, monto)
        return self.obtener_saldo_disponible(actor_id)

    def liberar_saldo(self, actor_id: str, monto: int) -> SaldoActorDTO:
        """Libera `monto` de la reserva activa del Actor (cancelación de Asignación, ADR-0003)."""
        if monto <= 0:
            raise ValueError("El monto a liberar debe ser mayor que 0.")
        if self._repo.obtener_actor(actor_id) is None:
            raise KeyError(f"Actor '{actor_id}' no encontrado.")
        self._repo.ajustar_reserva(actor_id, -monto)
        return self.obtener_saldo_disponible(actor_id)

    def obtener_bolsa_total(self, emergencia_id: str) -> BolsaTotalDTO:
        total = sum(
            c.equivalente_cop or 0
            for c in self._repo.listar_compromisos_emergencia(emergencia_id)
            if c.estado == "VERIFICADO"
        )
        return BolsaTotalDTO(emergencia_id=emergencia_id, bolsa_total_cop=total)
