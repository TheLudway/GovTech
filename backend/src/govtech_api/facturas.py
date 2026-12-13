from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path
from uuid import uuid4

from govtech_api.asignaciones import AsignacionService
from govtech_api.bitacora import BitacoraAuditable
from govtech_api.detect_duplicates import check_duplicate_by_ocr_data
from govtech_api.factura_verificacion import (
    FacturaVerificacionGateway,
    VerificacionExternaError,
)
from govtech_api.facturas_schemas import (
    CargarFacturaRequest,
    ConstanciaRecibidoDTO,
    EstadoFactura,
    FacturaDTO,
    RegistrarConstanciaRequest,
    VerificacionExternaDTO,
)

_NO_APLICABLE = "NO_APLICABLE"


class DuplicidadConfirmadaError(ValueError):
    """Bloqueo Duro: el CUFE o la firma documental de la Factura ya se usó en otra operación."""


class FacturaRepository:
    """Persiste Facturas y Constancias de Recibido en SQLite: no vive en memoria del proceso."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS facturas (factura_id TEXT PRIMARY KEY, datos TEXT NOT NULL)"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS constancias_recibido ("
            "constancia_id TEXT PRIMARY KEY, asignacion_id TEXT NOT NULL, datos TEXT NOT NULL)"
        )
        self._conn.commit()

    @classmethod
    def conectar(cls, db_path: str) -> FacturaRepository:
        """Abre (y crea si falta) la base SQLite en `db_path`, o una efímera con `:memory:`."""
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        return cls(sqlite3.connect(db_path, check_same_thread=False))

    def guardar_factura(self, factura: FacturaDTO) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO facturas (factura_id, datos) VALUES (?, ?)",
            (factura.factura_id, factura.model_dump_json()),
        )
        self._conn.commit()

    def obtener_factura(self, factura_id: str) -> FacturaDTO | None:
        row = self._conn.execute(
            "SELECT datos FROM facturas WHERE factura_id = ?", (factura_id,)
        ).fetchone()
        return FacturaDTO.model_validate_json(row[0]) if row else None

    def listar_facturas(self) -> list[FacturaDTO]:
        rows = self._conn.execute("SELECT datos FROM facturas").fetchall()
        return [FacturaDTO.model_validate_json(row[0]) for row in rows]

    def listar_facturas_asignacion(self, asignacion_id: str) -> list[FacturaDTO]:
        return [f for f in self.listar_facturas() if f.asignacion_id == asignacion_id]

    def guardar_constancia(self, constancia: ConstanciaRecibidoDTO) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO constancias_recibido (constancia_id, asignacion_id, datos) VALUES (?, ?, ?)",
            (constancia.constancia_id, constancia.asignacion_id, constancia.model_dump_json()),
        )
        self._conn.commit()

    def obtener_constancia(self, constancia_id: str) -> ConstanciaRecibidoDTO | None:
        row = self._conn.execute(
            "SELECT datos FROM constancias_recibido WHERE constancia_id = ?", (constancia_id,)
        ).fetchone()
        return ConstanciaRecibidoDTO.model_validate_json(row[0]) if row else None

    def listar_constancias_asignacion(self, asignacion_id: str) -> list[ConstanciaRecibidoDTO]:
        rows = self._conn.execute(
            "SELECT datos FROM constancias_recibido WHERE asignacion_id = ?", (asignacion_id,)
        ).fetchall()
        return [ConstanciaRecibidoDTO.model_validate_json(row[0]) for row in rows]


def _firma(numero_factura: str, fecha_emision: str, monto: int, nit_emisor: str) -> dict[str, object]:
    return {
        "numero_factura": numero_factura,
        "fecha_emision": fecha_emision,
        "monto_total": monto,
        "nit_emisor": nit_emisor,
    }


class FacturaService:
    """Seam único de aplicación para Factura, Verificación Externa, Duplicados y Constancia de
    Recibido, todos atados a una Asignación existente (#27)."""

    def __init__(
        self,
        repo: FacturaRepository,
        resolve_asignacion_service: Callable[[], AsignacionService],
        gateway: FacturaVerificacionGateway,
        today: Callable[[], date] | None = None,
        bitacora: BitacoraAuditable | None = None,
    ) -> None:
        self._repo = repo
        self._resolve_asignacion_service = resolve_asignacion_service
        self._gateway = gateway
        self._today = today or date.today
        # La Bitácora es única para toda la plataforma: create_app() inyecta la compartida.
        self._bitacora = bitacora if bitacora is not None else BitacoraAuditable()

    def obtener_factura(self, factura_id: str) -> FacturaDTO:
        factura = self._repo.obtener_factura(factura_id)
        if factura is None:
            raise KeyError(f"Factura '{factura_id}' no encontrada.")
        return factura

    def listar_facturas_asignacion(self, asignacion_id: str) -> list[FacturaDTO]:
        return self._repo.listar_facturas_asignacion(asignacion_id)

    def listar_constancias_asignacion(self, asignacion_id: str) -> list[ConstanciaRecibidoDTO]:
        return self._repo.listar_constancias_asignacion(asignacion_id)

    def _es_duplicada(self, req: CargarFacturaRequest, existentes: list[FacturaDTO]) -> bool:
        cufe = req.cufe.strip().upper()
        if cufe != _NO_APLICABLE and any(f.cufe == cufe for f in existentes):
            return True

        # Reutiliza el detector existente (detect_duplicates.py) con un registro reconstruido a
        # partir de lo persistido: su firma agrupa número de factura + fecha + monto + NIT, no solo
        # el CUFE, para no depender únicamente de un campo que puede faltar ("NO_APLICABLE").
        registro: dict[tuple[str, str, str, str], list[str]] = {}
        for f in existentes:
            check_duplicate_by_ocr_data(_firma(f.numero_factura, f.fecha_emision, f.monto, f.nit_emisor), registro)
        es_duplicada, _ = check_duplicate_by_ocr_data(
            _firma(req.numero_factura, req.fecha_emision, req.monto, req.nit_emisor), registro
        )
        return es_duplicada

    async def _verificar_dian(self, cufe: str, fecha: str) -> VerificacionExternaDTO:
        if cufe == _NO_APLICABLE:
            return VerificacionExternaDTO(
                fuente="DIAN",
                metodo="CUFE",
                fecha_consulta=fecha,
                resultado="NO_APLICABLE",
                detalle="Documento soporte no obligado a facturación electrónica.",
            )
        try:
            resultado = await self._gateway.verificar_dian(cufe)
        except VerificacionExternaError as exc:
            return VerificacionExternaDTO(
                fuente="DIAN", metodo="CUFE", fecha_consulta=fecha, resultado="PENDIENTE", detalle=str(exc)
            )
        return VerificacionExternaDTO(
            fuente="DIAN",
            metodo="CUFE",
            fecha_consulta=fecha,
            resultado=resultado.estado,
            detalle=f"valor_dian_cop={resultado.valor_dian_cop}",
        )

    async def _verificar_secop(self, concepto: str, fecha: str) -> VerificacionExternaDTO:
        try:
            referencia = await self._gateway.consultar_referencia_secop(concepto)
        except VerificacionExternaError as exc:
            return VerificacionExternaDTO(
                fuente="SECOP",
                metodo="referencia_por_concepto",
                fecha_consulta=fecha,
                resultado="PENDIENTE",
                detalle=str(exc),
            )
        return VerificacionExternaDTO(
            fuente="SECOP",
            metodo="referencia_por_concepto",
            fecha_consulta=fecha,
            resultado="CONFIRMADO",
            detalle=f"referencia_precio_cop={referencia.referencia_precio_cop}",
        )

    async def cargar_factura(self, req: CargarFacturaRequest) -> FacturaDTO:
        asignacion = self._resolve_asignacion_service().obtener_asignacion(req.asignacion_id)
        if asignacion.estado != "APROBADA":
            raise ValueError(
                f"La Asignación '{req.asignacion_id}' no está APROBADA (estado actual: {asignacion.estado})."
            )

        existentes = self._repo.listar_facturas()
        if self._es_duplicada(req, existentes):
            fecha_bloqueo = self._today().isoformat()
            self._bitacora.registrar(
                fecha=fecha_bloqueo,
                tipo_evento="FACTURA_DUPLICADA_BLOQUEADA",
                responsable=req.cargado_por.strip(),
                resumen=(
                    f"Factura {req.numero_factura} bloqueada sobre Asignación {req.asignacion_id}: "
                    "Duplicidad Confirmada de Factura."
                ),
                evidencia_ref=req.cufe.strip().upper(),
                origen="PLATAFORMA",
                emergencia_id=asignacion.emergencia_id,
            )
            raise DuplicidadConfirmadaError(
                "Duplicidad Confirmada de Factura: el CUFE o documento tributario ya se usó en otra operación."
            )

        fecha = self._today().isoformat()
        cufe = req.cufe.strip().upper()
        verificacion_dian = await self._verificar_dian(cufe, fecha)
        verificacion_secop = await self._verificar_secop(req.concepto, fecha)

        estado: EstadoFactura
        if verificacion_dian.resultado == "RECHAZADO":
            estado = "RECHAZADA_DIAN"
        elif verificacion_dian.resultado == "PENDIENTE" or verificacion_secop.resultado == "PENDIENTE":
            estado = "PENDIENTE_VERIFICACION"
        else:
            estado = "VALIDADA"

        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="FACTURA_CARGADA",
            responsable=req.cargado_por.strip(),
            resumen=(
                f"Factura {req.numero_factura} cargada sobre Asignación {req.asignacion_id}: "
                f"estado {estado} (DIAN={verificacion_dian.resultado}, SECOP={verificacion_secop.resultado})."
            ),
            evidencia_ref=cufe,
            origen="PLATAFORMA",
            emergencia_id=asignacion.emergencia_id,
            datos={"estado": estado, "monto": req.monto},
        )
        factura = FacturaDTO(
            factura_id=f"FAC-{uuid4().hex[:10].upper()}",
            asignacion_id=req.asignacion_id,
            emergencia_id=asignacion.emergencia_id,
            cufe=cufe,
            numero_factura=req.numero_factura.strip(),
            nit_emisor=req.nit_emisor.strip(),
            monto=req.monto,
            fecha_emision=req.fecha_emision.strip(),
            concepto=req.concepto.strip(),
            estado=estado,
            verificacion_dian=verificacion_dian,
            verificacion_secop=verificacion_secop,
            cargado_por=req.cargado_por.strip(),
            fecha_carga=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar_factura(factura)
        return factura

    def obtener_constancia(self, constancia_id: str) -> ConstanciaRecibidoDTO:
        constancia = self._repo.obtener_constancia(constancia_id)
        if constancia is None:
            raise KeyError(f"Constancia de Recibido '{constancia_id}' no encontrada.")
        return constancia

    def registrar_constancia(self, req: RegistrarConstanciaRequest) -> ConstanciaRecibidoDTO:
        asignacion = self._resolve_asignacion_service().obtener_asignacion(req.asignacion_id)
        if not req.aprobado_por_responsable_en_terreno:
            # Una hoja editable sin esta aprobación no basta por sí sola como Constancia válida.
            raise ValueError(
                "La Constancia de Recibido requiere la aprobación del responsable en terreno; "
                "una hoja sin aprobar no basta por sí sola."
            )

        fecha = self._today().isoformat()
        responsable_terreno = req.responsable_en_terreno.strip()
        entrada = self._bitacora.registrar(
            fecha=fecha,
            tipo_evento="CONSTANCIA_RECIBIDO_REGISTRADA",
            responsable=req.registrado_por.strip(),
            resumen=(
                f"Constancia de Recibido para Asignación {req.asignacion_id} en "
                f"{req.municipio.strip()}{' (Entrega Parcial)' if req.entrega_parcial else ''}, "
                f"aprobada por {responsable_terreno} en terreno."
            ),
            evidencia_ref=req.asignacion_id,
            origen="PLATAFORMA",
            emergencia_id=asignacion.emergencia_id,
        )
        constancia = ConstanciaRecibidoDTO(
            constancia_id=f"CON-{uuid4().hex[:10].upper()}",
            asignacion_id=req.asignacion_id,
            emergencia_id=asignacion.emergencia_id,
            cantidad_entregada=req.cantidad_entregada.strip(),
            monto_recibido_cop=req.monto_recibido_cop,
            fecha_entrega=req.fecha_entrega.strip(),
            estado_bienes=req.estado_bienes.strip(),
            municipio=req.municipio.strip(),
            entrega_parcial=req.entrega_parcial,
            responsable_en_terreno=responsable_terreno,
            registrado_por=req.registrado_por.strip(),
            fecha_registro=fecha,
            bitacora_seqs=[entrada.seq],
        )
        self._repo.guardar_constancia(constancia)
        return constancia
