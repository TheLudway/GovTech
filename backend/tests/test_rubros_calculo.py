from __future__ import annotations

from datetime import date

import pytest

from govtech_api.bitacora import BitacoraAuditable
from govtech_api.rubros import RubroRepository, RubroService, calcular_rubro, tope
from govtech_api.rubros_schemas import CrearRubroRequest, ReasignarRubroRequest, RubroRegistroDTO


def _registro(*, porcentaje_pb: int = 2500, asignado: int = 100_000_000_000) -> RubroRegistroDTO:
    return RubroRegistroDTO(
        emergencia_id="EMG-2026-CHOCO",
        codigo="RUB-AGUA",
        nombre="Agua y Saneamiento",
        porcentaje_pb=porcentaje_pb,
        asignado=asignado,
        creado_por="Coordinador",
        fecha_creacion="2026-12-13",
    )


def test_tope_es_bolsa_por_porcentaje() -> None:
    assert tope(500_000_000_000, 2500) == 125_000_000_000
    assert tope(0, 2500) == 0


def test_calcular_rubro_dentro_del_tope() -> None:
    rubro = calcular_rubro(_registro(porcentaje_pb=2500, asignado=100_000_000_000), 500_000_000_000)
    assert rubro.tope_cop == 125_000_000_000
    assert rubro.estado == "DENTRO_DEL_TOPE"
    assert rubro.cupo_disponible_cop == 25_000_000_000
    assert rubro.exceso_cop == 0


def test_una_reduccion_de_la_bolsa_total_deja_el_rubro_sobre_tope_sin_tocar_lo_asignado() -> None:
    """ADR-0001: 'Si una reducción válida de la Bolsa Total... deja un Rubro con asignaciones
    superiores a su nuevo tope, las asignaciones aprobadas se conservan... y el Rubro queda SOBRE
    TOPE (BLOQUEADO)'. Como el Tope se calcula en vivo (nunca se guarda), esto no necesita lógica
    de bloqueo propia: basta con que la Bolsa Total vigente baje para que el siguiente cálculo lo
    refleje."""
    registro = _registro(porcentaje_pb=2500, asignado=100_000_000_000)

    antes = calcular_rubro(registro, 500_000_000_000)
    assert antes.estado == "DENTRO_DEL_TOPE"

    # La Bolsa Total baja (p. ej. por una futura cancelación de Compromiso Presupuestal, #27).
    despues = calcular_rubro(registro, 300_000_000_000)
    assert despues.tope_cop == 75_000_000_000
    assert despues.estado == "SOBRE_TOPE"
    assert despues.asignado == 100_000_000_000  # lo asignado no se invalida
    assert despues.cupo_disponible_cop == 0
    assert despues.exceso_cop == 25_000_000_000


def test_crear_rubro_ya_sobre_tope_se_bloquea_desde_el_alta() -> None:
    repo = RubroRepository.conectar(":memory:")
    service = RubroService(
        repo=repo,
        obtener_bolsa_total=lambda _emergencia_id: 500_000_000_000,
        today=lambda: date(2026, 12, 13),
        bitacora=BitacoraAuditable(),
    )
    with pytest.raises(ValueError, match="supera el tope"):
        service.crear_rubro(
            CrearRubroRequest(
                emergencia_id="EMG-2026-CHOCO",
                codigo="RUB-AGUA",
                nombre="Agua",
                porcentaje_pb=1000,  # tope 50.000M
                asignado=100_000_000_000,  # no cabe: se bloquea desde el alta
                responsable="Coordinador",
            )
        )


def test_reasignar_empeora_un_rubro_que_ya_quedo_sobre_tope_por_la_bolsa_total_se_bloquea() -> None:
    bolsa_actual = {"valor": 500_000_000_000}
    repo = RubroRepository.conectar(":memory:")
    service = RubroService(
        repo=repo,
        obtener_bolsa_total=lambda _emergencia_id: bolsa_actual["valor"],
        today=lambda: date(2026, 12, 13),
        bitacora=BitacoraAuditable(),
    )
    service.crear_rubro(
        CrearRubroRequest(
            emergencia_id="EMG-2026-CHOCO",
            codigo="RUB-AGUA",
            nombre="Agua",
            porcentaje_pb=2500,  # tope inicial 125.000M, asignado 100.000M cabe
            asignado=100_000_000_000,
            responsable="Coordinador",
        )
    )
    service.crear_rubro(
        CrearRubroRequest(
            emergencia_id="EMG-2026-CHOCO",
            codigo="RUB-SALUD",
            nombre="Salud",
            porcentaje_pb=1000,
            responsable="Coordinador",
        )
    )

    # La Bolsa Total baja: RUB-AGUA queda SOBRE_TOPE (tope 50.000M < asignado 100.000M) sin que
    # nadie lo haya pedido.
    bolsa_actual["valor"] = 200_000_000_000
    assert service.obtener_rubro("EMG-2026-CHOCO", "RUB-AGUA").estado == "SOBRE_TOPE"

    # Reducirle encima el porcentaje empeoraría el exceso: se bloquea.
    with pytest.raises(ValueError, match="por debajo de lo"):
        service.reasignar(
            "EMG-2026-CHOCO",
            ReasignarRubroRequest(
                origen="RUB-AGUA",
                destino="RUB-SALUD",
                puntos_pb=500,
                motivo="Intentar reducir aún más un rubro ya sobre tope por la Bolsa Total",
                responsable="Coordinador",
            ),
        )
