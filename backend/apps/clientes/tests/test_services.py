"""Tests de reglas de negocio de clientes (test_rnXX_...). Se agregan con cada regla."""

from datetime import date, time
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.clientes import selectors, services
from apps.clientes.models import DiaSemana, Zona
from core.exceptions import ConflictoError

from .factories import ClienteFactory, ZonaFactory

pytestmark = pytest.mark.django_db

LUNES, MARTES, VIERNES, SABADO = (
    DiaSemana.LUNES,
    DiaSemana.MARTES,
    DiaSemana.VIERNES,
    DiaSemana.SABADO,
)


# --- crear y editar -----------------------------------------------------------


def test_crear_zona_guarda_los_dias_ordenados_y_el_nombre_sin_espacios():
    zona = services.crear_zona(
        nombre="  Zona Norte ",
        dias_reparto=[VIERNES, MARTES],
        hora_corte=time(18, 0),
        monto_minimo=Decimal("150000.00"),
    )

    zona.refresh_from_db()
    assert zona.nombre == "Zona Norte"
    assert zona.dias_reparto == [MARTES, VIERNES]
    assert zona.hora_corte == time(18, 0)
    assert zona.monto_minimo == Decimal("150000.00")
    assert zona.activo


def test_los_dias_coinciden_con_weekday_de_python():
    # RN-02 (Sprint 4) compara los días de reparto con date.weekday().
    assert date(2026, 12, 1).weekday() == MARTES  # martes 1/12/2026
    assert date(2026, 12, 5).weekday() == SABADO


def test_editar_zona_cambia_solo_los_campos_recibidos():
    zona = ZonaFactory(nombre="Zona Sur", monto_minimo=Decimal("100000.00"))

    services.editar_zona(zona=zona, dias_reparto=[SABADO, LUNES, LUNES])

    zona.refresh_from_db()
    assert zona.dias_reparto == [LUNES, SABADO]
    assert zona.nombre == "Zona Sur"
    assert zona.monto_minimo == Decimal("100000.00")


def test_editar_zona_sin_cambios_no_toca_la_base():
    zona = ZonaFactory()
    antes = zona.actualizado_en

    services.editar_zona(zona=zona)

    zona.refresh_from_db()
    assert zona.actualizado_en == antes


# --- RN-09 · baja lógica -------------------------------------------------------


def test_rn09_desactivar_zona_sin_clientes_activos():
    zona = ZonaFactory()

    services.desactivar_zona(zona=zona)

    zona.refresh_from_db()
    assert not zona.activo
    assert Zona.objects.filter(pk=zona.pk).exists()  # sigue en la tabla


def test_rn09_desactivar_es_idempotente():
    zona = ZonaFactory(activo=False)

    services.desactivar_zona(zona=zona)

    zona.refresh_from_db()
    assert not zona.activo


def test_rn09_no_se_puede_desactivar_una_zona_con_clientes_activos():
    zona = ZonaFactory(nombre="Zona Norte")
    ClienteFactory.create_batch(3, zona=zona)
    ClienteFactory(zona=zona, activo=False)  # los inactivos no cuentan

    with pytest.raises(ConflictoError) as error:
        services.desactivar_zona(zona=zona)

    assert error.value.codigo == "RN-09"
    assert error.value.status_code == 409
    assert "Zona Norte" in error.value.detalle
    assert "3 cliente(s) activo(s)" in error.value.detalle
    zona.refresh_from_db()
    assert zona.activo


def test_rn09_se_puede_desactivar_una_zona_con_solo_clientes_inactivos():
    zona = ZonaFactory()
    ClienteFactory(zona=zona, activo=False)

    services.desactivar_zona(zona=zona)

    zona.refresh_from_db()
    assert not zona.activo


def test_contar_clientes_activos_solo_cuenta_los_activos_de_la_zona():
    zona = ZonaFactory()
    ClienteFactory.create_batch(2, zona=zona)
    ClienteFactory(zona=zona, activo=False)
    ClienteFactory()  # de otra zona

    assert selectors.contar_clientes_activos(zona) == 2
    assert selectors.contar_clientes_activos(ZonaFactory()) == 0


def test_activar_zona_es_idempotente():
    zona = ZonaFactory(activo=False)

    services.activar_zona(zona=zona)
    services.activar_zona(zona=zona)

    zona.refresh_from_db()
    assert zona.activo


# --- selectors ----------------------------------------------------------------


def test_listar_zonas_ordena_por_nombre_y_filtra_por_activo():
    sur = ZonaFactory(nombre="Zona Sur")
    norte = ZonaFactory(nombre="Zona Norte")
    centro = ZonaFactory(nombre="Zona Centro", activo=False)

    assert list(selectors.listar_zonas()) == [centro, norte, sur]
    assert list(selectors.listar_zonas(activo=True)) == [norte, sur]
    assert list(selectors.listar_zonas(activo=False)) == [centro]


def test_nombre_de_zona_en_uso_no_distingue_mayusculas_y_excluye_la_propia():
    norte = ZonaFactory(nombre="Zona Norte")

    assert selectors.nombre_de_zona_en_uso(" zona NORTE ")
    assert not selectors.nombre_de_zona_en_uso("Zona Norte", excluir_id=norte.pk)
    assert not selectors.nombre_de_zona_en_uso("Zona Oeste")


# --- restricciones de la base (respaldo de las validaciones) -------------------


@pytest.mark.parametrize(
    ("campos", "descripcion"),
    [
        ({"dias_reparto": []}, "sin días de reparto"),
        ({"dias_reparto": [6]}, "domingo"),
        ({"dias_reparto": [-1]}, "día negativo"),
        ({"monto_minimo": Decimal("-0.01")}, "monto negativo"),
    ],
)
def test_la_base_rechaza_zonas_invalidas(campos, descripcion):
    with pytest.raises(IntegrityError), transaction.atomic():
        ZonaFactory(**campos)


def test_la_base_rechaza_nombres_que_solo_difieren_en_mayusculas():
    ZonaFactory(nombre="Zona Norte")

    with pytest.raises(IntegrityError), transaction.atomic():
        ZonaFactory(nombre="ZONA NORTE")


def test_monto_minimo_cero_es_valido():
    assert ZonaFactory(monto_minimo=Decimal("0")).monto_minimo == Decimal("0")
