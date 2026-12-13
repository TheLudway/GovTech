from __future__ import annotations

import math
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

from govtech_api.bitacora import BitacoraAuditable
from govtech_api.rubros_schemas import (
    MAX_PB,
    CrearRubroRequest,
    EstadoRubro,
    ReasignarRubroRequest,
    ResumenRubrosDTO,
    RubroDTO,
    RubroRegistroDTO,
    SugerenciaReasignacionDTO,
)

RESERVA = "RESERVA"


def tope(bolsa_total_cop: int, porcentaje_pb: int) -> int:
    """Bolsa Total × porcentaje, igual que `tope()` en rubros.domain.ts."""
    return (bolsa_total_cop * porcentaje_pb) // MAX_PB


def calcular_rubro(registro: RubroRegistroDTO, bolsa_total_cop: int) -> RubroDTO:
    tope_cop = tope(bolsa_total_cop, registro.porcentaje_pb)
    estado: EstadoRubro = "SOBRE_TOPE" if registro.asignado > tope_cop else "DENTRO_DEL_TOPE"
    return RubroDTO(
        **registro.model_dump(),
        bolsa_total_cop=bolsa_total_cop,
        tope_cop=tope_cop,
        cupo_disponible_cop=max(0, tope_cop - registro.asignado),
        exceso_cop=max(0, registro.asignado - tope_cop),
        estado=estado,
    )


class RubroRepository:
    """Persiste Rubros y sus Topes en SQLite: no vive en memoria del proceso ni del navegador."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS rubros ("
            "emergencia_id TEXT NOT NULL, codigo TEXT NOT NULL, datos TEXT NOT NULL, "
            "PRIMARY KEY (emergencia_id, codigo))"
        )
        self._conn.commit()

    @classmethod
    def conectar(cls, db_path: str) -> RubroRepository:
        """Abre (y crea si falta) la base SQLite en `db_path`, o una efímera con `:memory:`."""
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(db_path, check_same_thread=False))

    def guardar(self, registro: RubroRegistroDTO) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO rubros (emergencia_id, codigo, datos) VALUES (?, ?, ?)",
            (registro.emergencia_id, registro.codigo, registro.model_dump_json()),
        )
        self._conn.commit()

    def obtener(self, emergencia_id: str, codigo: str) -> RubroRegistroDTO | None:
        row = self._conn.execute(
            "SELECT datos FROM rubros WHERE emergencia_id = ? AND codigo = ?",
            (emergencia_id, codigo),
        ).fetchone()
        return RubroRegistroDTO.model_validate_json(row[0]) if row else None

    def listar(self, emergencia_id: str) -> list[RubroRegistroDTO]:
        rows = self._conn.execute(
            "SELECT datos FROM rubros WHERE emergencia_id = ?", (emergencia_id,)
        ).fetchall()
        return [RubroRegistroDTO.model_validate_json(row[0]) for row in rows]


class RubroService:
    """Seam único de aplicación para Rubros, sus Topes y su Bitácora (ADR-0001)."""

    def __init__(
        self,
        repo: RubroRepository,
        obtener_bolsa_total: Callable[[str], int],
        today: Callable[[], date] | None = None,
        bitacora: BitacoraAuditable | None = None,
    ) -> None:
        self._repo = repo
        self._obtener_bolsa_total = obtener_bolsa_total
        self._today = today or date.today
        # La Bitácora es única para toda la plataforma: create_app() inyecta la compartida.
        self._bitacora = bitacora if bitacora is not None else BitacoraAuditable()

    def _suma_pb(self, emergencia_id: str, excluir: str | None = None) -> int:
        return sum(r.porcentaje_pb for r in self._repo.listar(emergencia_id) if r.codigo != excluir)

    def crear_rubro(self, req: CrearRubroRequest) -> RubroDTO:
        emergencia_id = req.emergencia_id.strip()
        codigo = req.codigo.strip().upper()
        if self._repo.obtener(emergencia_id, codigo) is not None:
            raise ValueError(f"'{codigo}' ya está asociado a la Emergencia '{emergencia_id}'.")

        suma_despues = self._suma_pb(emergencia_id) + req.porcentaje_pb
        if suma_despues > MAX_PB:
            raise ValueError(
                f"La suma de porcentajes quedaría en {suma_despues / 100:.2f}% (máximo 100%, ADR-0001)."
            )

        bolsa = self._obtener_bolsa_total(emergencia_id)
        tope_cop = tope(bolsa, req.porcentaje_pb)
        if req.asignado > tope_cop:
            raise ValueError(
                f"El valor asignado ({req.asignado} COP) supera el tope ({tope_cop} COP) de este Rubro."
            )

        fecha = self._today().isoformat()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="RUBRO_CREADO",
            responsable=req.responsable.strip(),
            resumen=(
                f"Rubro {codigo} ({req.nombre.strip()}) creado en la Emergencia {emergencia_id} "
                f"con {req.porcentaje_pb / 100:.2f}% de la Bolsa Total."
            ),
            evidencia_ref=codigo,
            origen="PLATAFORMA",
            emergencia_id=emergencia_id,
            datos={"codigo": codigo, "porcentaje_pb": req.porcentaje_pb, "asignado": req.asignado},
        )
        registro = RubroRegistroDTO(
            emergencia_id=emergencia_id,
            codigo=codigo,
            nombre=req.nombre.strip(),
            porcentaje_pb=req.porcentaje_pb,
            asignado=req.asignado,
            creado_por=req.responsable.strip(),
            fecha_creacion=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar(registro)
        return calcular_rubro(registro, bolsa)

    def obtener_rubro(self, emergencia_id: str, codigo: str) -> RubroDTO:
        registro = self._repo.obtener(emergencia_id, codigo.strip().upper())
        if registro is None:
            raise KeyError(f"Rubro '{codigo}' no encontrado en la Emergencia '{emergencia_id}'.")
        return calcular_rubro(registro, self._obtener_bolsa_total(emergencia_id))

    def listar_rubros(self, emergencia_id: str) -> list[RubroDTO]:
        bolsa = self._obtener_bolsa_total(emergencia_id)
        return [calcular_rubro(r, bolsa) for r in self._repo.listar(emergencia_id)]

    def obtener_resumen(self, emergencia_id: str) -> ResumenRubrosDTO:
        bolsa = self._obtener_bolsa_total(emergencia_id)
        distribuido_pb = self._suma_pb(emergencia_id)
        reserva_pb = MAX_PB - distribuido_pb
        return ResumenRubrosDTO(
            emergencia_id=emergencia_id,
            bolsa_total_cop=bolsa,
            distribuido_pb=distribuido_pb,
            reserva_pb=reserva_pb,
            reserva_cop=tope(bolsa, reserva_pb) if reserva_pb > 0 else 0,
        )

    def ajustar_asignado(self, emergencia_id: str, codigo: str, delta_cop: int) -> RubroDTO:
        """Suma `delta_cop` (puede ser negativo) al Total Asignado de un Rubro (Asignación, #27)."""
        registro = self._repo.obtener(emergencia_id, codigo.strip().upper())
        if registro is None:
            raise KeyError(f"Rubro '{codigo}' no encontrado en la Emergencia '{emergencia_id}'.")
        nuevo_asignado = registro.asignado + delta_cop
        if nuevo_asignado < 0:
            raise ValueError(
                f"El Total Asignado de '{codigo}' no puede quedar negativo "
                f"({registro.asignado} COP − {-delta_cop} COP)."
            )
        self._repo.guardar(registro.model_copy(update={"asignado": nuevo_asignado}))
        return self.obtener_rubro(emergencia_id, codigo)

    def sugerir_reasignacion(
        self, emergencia_id: str, codigo_destino: str, faltante_cop: int
    ) -> list[SugerenciaReasignacionDTO]:
        """Candidatos (otros Rubros con Cupo Disponible, o la reserva sin distribuir) para cubrir
        `faltante_cop` reasignando puntos porcentuales, sin frenar la compra urgente que los pidió."""
        bolsa = self._obtener_bolsa_total(emergencia_id)
        if bolsa <= 0:
            return []
        sugerencias = [
            SugerenciaReasignacionDTO(
                origen=r.codigo,
                puntos_pb_sugeridos=math.ceil(min(r.cupo_disponible_cop, faltante_cop) * MAX_PB / bolsa),
                cupo_disponible_cop=r.cupo_disponible_cop,
            )
            for r in self.listar_rubros(emergencia_id)
            if r.codigo != codigo_destino.strip().upper() and r.cupo_disponible_cop > 0
        ]
        resumen = self.obtener_resumen(emergencia_id)
        if resumen.reserva_pb > 0:
            sugerencias.append(
                SugerenciaReasignacionDTO(
                    origen=RESERVA,
                    puntos_pb_sugeridos=min(
                        resumen.reserva_pb, math.ceil(faltante_cop * MAX_PB / bolsa)
                    ),
                    cupo_disponible_cop=resumen.reserva_cop,
                )
            )
        return sorted(sugerencias, key=lambda s: -s.cupo_disponible_cop)[:3]

    def reasignar(self, emergencia_id: str, req: ReasignarRubroRequest) -> list[RubroDTO]:
        origen = req.origen.strip().upper()
        destino = req.destino.strip().upper()
        if origen == destino:
            raise ValueError("El origen y el destino deben ser distintos.")

        registro_origen = None if origen == RESERVA else self._repo.obtener(emergencia_id, origen)
        if origen != RESERVA and registro_origen is None:
            raise KeyError(f"Rubro '{origen}' no encontrado en la Emergencia '{emergencia_id}'.")
        registro_destino = None if destino == RESERVA else self._repo.obtener(emergencia_id, destino)
        if destino != RESERVA and registro_destino is None:
            raise KeyError(f"Rubro '{destino}' no encontrado en la Emergencia '{emergencia_id}'.")

        disponible = (
            (MAX_PB - self._suma_pb(emergencia_id)) if registro_origen is None else registro_origen.porcentaje_pb
        )
        if req.puntos_pb > disponible:
            raise ValueError(f"{origen} solo tiene {max(0, disponible) / 100:.2f}% disponible para mover.")

        bolsa = self._obtener_bolsa_total(emergencia_id)
        if registro_origen is not None:
            antes = calcular_rubro(registro_origen, bolsa)
            despues_preview = calcular_rubro(
                registro_origen.model_copy(
                    update={"porcentaje_pb": registro_origen.porcentaje_pb - req.puntos_pb}
                ),
                bolsa,
            )
            if despues_preview.estado == "SOBRE_TOPE" and (
                antes.estado != "SOBRE_TOPE" or despues_preview.exceso_cop > antes.exceso_cop
            ):
                raise ValueError(
                    f"{origen} quedaría con un tope ({despues_preview.tope_cop} COP) por debajo de lo "
                    f"asignado ({registro_origen.asignado} COP)."
                )

        fecha = self._today().isoformat()
        motivo = req.motivo.strip()
        # Primero la bitácora: si no se puede registrar, el cambio no se aplica (igual que el resto
        # de la plataforma, incluido el store que este endpoint reemplaza en el front).
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="RUBRO_REASIGNADO",
            responsable=req.responsable.strip(),
            resumen=f"Movió {req.puntos_pb / 100:.2f}% de {origen} a {destino}. Motivo: {motivo}.",
            evidencia_ref=f"{origen}->{destino}",
            origen="PLATAFORMA",
            emergencia_id=emergencia_id,
            motivo=motivo,
            datos={"origen": origen, "destino": destino, "puntos_pb": req.puntos_pb},
        )

        actualizados: list[RubroDTO] = []
        if registro_origen is not None:
            self._repo.guardar(
                registro_origen.model_copy(
                    update={
                        "porcentaje_pb": registro_origen.porcentaje_pb - req.puntos_pb,
                        "bitacora_seqs": [*registro_origen.bitacora_seqs, entrada.seq],
                    }
                )
            )
            actualizados.append(self.obtener_rubro(emergencia_id, origen))
        if registro_destino is not None:
            self._repo.guardar(
                registro_destino.model_copy(
                    update={
                        "porcentaje_pb": registro_destino.porcentaje_pb + req.puntos_pb,
                        "bitacora_seqs": [*registro_destino.bitacora_seqs, entrada.seq],
                    }
                )
            )
            actualizados.append(self.obtener_rubro(emergencia_id, destino))
        return actualizados
