"""Migración clientes 0003: los clientes que ya existían reciben la lista "General"."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("clientes", "0002_cliente"), ("catalogo", "0002_listas_precios")]
DESPUES = [("clientes", "0003_cliente_lista_precios")]


def migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.fixture
def apps_antes(transactional_db):
    """Base en el estado anterior a la migración; al terminar la deja al día."""
    apps = migrar(ANTES)
    yield apps
    migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())


def crear_cliente(apps, nombre, cuit):
    Zona = apps.get_model("clientes", "Zona")
    Cliente = apps.get_model("clientes", "Cliente")
    zona, _ = Zona.objects.get_or_create(
        nombre="Zona Norte",
        defaults={"dias_reparto": [1], "hora_corte": "18:00", "monto_minimo": 0},
    )
    return Cliente.objects.create(
        razon_social=nombre,
        nombre_fantasia=nombre,
        cuit=cuit,
        direccion="San Martín 1",
        localidad="Villa María",
        telefono="1",
        zona=zona,
    )


def test_los_clientes_sin_lista_reciben_la_lista_general(apps_antes):
    crear_cliente(apps_antes, "Almacén Uno", "30-71234567-1")
    crear_cliente(apps_antes, "Almacén Dos", "20-12345678-6")

    apps = migrar(DESPUES)

    Cliente = apps.get_model("clientes", "Cliente")
    ListaPrecios = apps.get_model("catalogo", "ListaPrecios")
    general = ListaPrecios.objects.get()
    assert general.nombre == "General"
    assert general.activo
    assert set(Cliente.objects.values_list("lista_precios_id", flat=True)) == {general.pk}


def test_reutiliza_una_lista_general_que_ya_exista(apps_antes):
    ListaPrecios = apps_antes.get_model("catalogo", "ListaPrecios")
    existente = ListaPrecios.objects.create(nombre="GENERAL")
    crear_cliente(apps_antes, "Almacén Uno", "30-71234567-1")

    apps = migrar(DESPUES)

    Cliente = apps.get_model("clientes", "Cliente")
    assert apps.get_model("catalogo", "ListaPrecios").objects.count() == 1
    assert Cliente.objects.get().lista_precios_id == existente.pk


def test_sin_clientes_no_crea_ninguna_lista(apps_antes):
    apps = migrar(DESPUES)

    assert not apps.get_model("catalogo", "ListaPrecios").objects.exists()
