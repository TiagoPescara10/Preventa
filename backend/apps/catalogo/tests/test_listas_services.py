"""Reglas de negocio y consultas de listas de precios y precios (HU-07)."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.catalogo import selectors, services
from apps.catalogo.models import ListaPrecios, Precio
from apps.clientes.tests.factories import ClienteFactory
from core.exceptions import ConflictoError

from .factories import ListaPreciosFactory, PrecioFactory, ProductoFactory

pytestmark = pytest.mark.django_db


def precios_de(lista):
    return dict(Precio.objects.filter(lista=lista).values_list("producto__codigo", "precio"))


# --- listas ---------------------------------------------------------------------


def test_crear_y_editar_lista():
    lista = services.crear_lista_precios(nombre="  Minorista ")
    assert lista.nombre == "Minorista"
    assert lista.activo

    services.editar_lista_precios(lista=lista, nombre=" Minorista 2027 ")
    services.editar_lista_precios(lista=lista)  # sin cambios

    lista.refresh_from_db()
    assert lista.nombre == "Minorista 2027"


def test_la_base_rechaza_nombre_de_lista_repetido_sin_distinguir_mayusculas():
    ListaPreciosFactory(nombre="Minorista")

    with pytest.raises(IntegrityError), transaction.atomic():
        ListaPrecios.objects.create(nombre="MINORISTA")


def test_desactivar_y_activar_lista_sin_clientes_activos():
    lista = ListaPreciosFactory()
    ClienteFactory(lista_precios=lista, activo=False)

    services.desactivar_lista_precios(lista=lista)
    services.desactivar_lista_precios(lista=lista)  # idempotente
    lista.refresh_from_db()
    assert not lista.activo

    services.activar_lista_precios(lista=lista)
    services.activar_lista_precios(lista=lista)  # idempotente
    lista.refresh_from_db()
    assert lista.activo


def test_rn09_no_se_puede_desactivar_una_lista_asignada_a_clientes_activos():
    lista = ListaPreciosFactory(nombre="Minorista")
    ClienteFactory.create_batch(2, lista_precios=lista)
    ClienteFactory(lista_precios=lista, activo=False)

    with pytest.raises(ConflictoError) as exc:
        services.desactivar_lista_precios(lista=lista)

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 409
    assert "Minorista" in exc.value.detalle
    assert "2 cliente(s) activo(s)" in exc.value.detalle
    lista.refresh_from_db()
    assert lista.activo


def test_una_lista_con_clientes_no_se_puede_borrar():
    cliente = ClienteFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        cliente.lista_precios.delete()


def test_error_lista_asignable():
    assert services.error_lista_asignable(ListaPreciosFactory()) is None
    inactiva = ListaPreciosFactory(nombre="Mayorista", activo=False)
    assert services.error_lista_asignable(inactiva) == (
        "La lista de precios Mayorista está inactiva: elegí una lista activa."
    )


# --- precios: restricciones de la base -----------------------------------------


def test_la_base_exige_un_solo_precio_por_lista_y_producto():
    precio = PrecioFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Precio.objects.create(lista=precio.lista, producto=precio.producto, precio=1)


@pytest.mark.parametrize("valor", [Decimal("0"), Decimal("-10.00")])
def test_la_base_exige_precio_mayor_a_cero(valor):
    with pytest.raises(IntegrityError), transaction.atomic():
        PrecioFactory(precio=valor)


def test_el_mismo_producto_tiene_precios_distintos_en_cada_lista():
    producto = ProductoFactory()
    PrecioFactory(producto=producto, precio=Decimal("100.00"))
    PrecioFactory(producto=producto, precio=Decimal("90.00"))

    assert Precio.objects.filter(producto=producto).count() == 2


def test_un_producto_con_precios_no_se_puede_borrar():
    precio = PrecioFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        precio.producto.delete()


# --- guardar varios precios -----------------------------------------------------


def test_guardar_precios_crea_cambia_y_quita():
    lista = ListaPreciosFactory()
    otra = ListaPreciosFactory()
    yerba = ProductoFactory(codigo="YER")
    azucar = ProductoFactory(codigo="AZU")
    aceite = ProductoFactory(codigo="ACE")
    PrecioFactory(lista=lista, producto=azucar, precio=Decimal("1000.00"))
    PrecioFactory(lista=lista, producto=aceite, precio=Decimal("2000.00"))
    PrecioFactory(lista=otra, producto=aceite, precio=Decimal("1800.00"))

    guardados, quitados = services.guardar_precios(
        lista=lista,
        precios=[
            (yerba.pk, Decimal("38500.00")),  # nuevo
            (azucar.pk, Decimal("1100.50")),  # cambia
            (aceite.pk, None),  # se quita
        ],
    )

    assert (guardados, quitados) == (2, 1)
    assert precios_de(lista) == {"YER": Decimal("38500.00"), "AZU": Decimal("1100.50")}
    assert precios_de(otra) == {"ACE": Decimal("1800.00")}  # otra lista no cambia


def test_guardar_precios_actualiza_la_fecha_de_los_cambiados():
    precio = PrecioFactory(precio=Decimal("10.00"))
    antes = precio.actualizado_en

    services.guardar_precios(lista=precio.lista, precios=[(precio.producto_id, Decimal("11"))])

    precio.refresh_from_db()
    assert precio.precio == Decimal("11.00")
    assert precio.actualizado_en > antes


def test_quitar_un_producto_que_no_esta_en_la_lista_no_falla():
    lista = ListaPreciosFactory()

    assert services.guardar_precios(lista=lista, precios=[(ProductoFactory().pk, None)]) == (0, 0)


def test_guardar_precios_es_atomico_si_falla_la_base():
    # El serializer valida antes, pero si la base rechaza un ítem (acá un precio 0 que
    # se saltea la validación) no queda guardado ningún cambio, ni los anteriores.
    lista = ListaPreciosFactory()
    existente = PrecioFactory(lista=lista, precio=Decimal("500.00"))
    a_quitar = PrecioFactory(lista=lista, precio=Decimal("700.00"))
    nuevo = ProductoFactory()

    with pytest.raises(IntegrityError):
        services.guardar_precios(
            lista=lista,
            precios=[
                (a_quitar.producto_id, None),
                (existente.producto_id, Decimal("550.00")),
                (nuevo.pk, Decimal("0")),
            ],
        )

    existente.refresh_from_db()
    assert existente.precio == Decimal("500.00")
    assert Precio.objects.filter(pk=a_quitar.pk).exists()
    assert not Precio.objects.filter(producto=nuevo).exists()


# --- selectors ------------------------------------------------------------------


def test_listar_listas_filtra_por_activo():
    ListaPreciosFactory(nombre="Mayorista")
    ListaPreciosFactory(nombre="Minorista", activo=False)

    assert [lista.nombre for lista in selectors.listar_listas_precios()] == [
        "Mayorista",
        "Minorista",
    ]
    assert [lista.nombre for lista in selectors.listar_listas_precios(activo=True)] == ["Mayorista"]


def test_nombre_de_lista_en_uso():
    lista = ListaPreciosFactory(nombre="Minorista")

    assert selectors.nombre_de_lista_en_uso(" minorista ")
    assert not selectors.nombre_de_lista_en_uso("Minorista", excluir_id=lista.pk)
    assert not selectors.nombre_de_lista_en_uso("Mayorista")


def test_contar_clientes_activos_de_lista():
    lista = ListaPreciosFactory()
    ClienteFactory.create_batch(2, lista_precios=lista)
    ClienteFactory(lista_precios=lista, activo=False)
    ClienteFactory()  # de otra lista

    assert selectors.contar_clientes_activos_de_lista(lista) == 2


def test_precios_de_lista_incluye_los_productos_sin_precio():
    lista = ListaPreciosFactory()
    yerba = ProductoFactory(nombre="Yerba", codigo="YER")
    ProductoFactory(nombre="Azúcar", codigo="AZU")
    PrecioFactory(lista=lista, producto=yerba, precio=Decimal("38500.00"))
    PrecioFactory(producto=ProductoFactory(nombre="Aceite"))  # precio en otra lista

    filas = {p.nombre: p.precio_en_lista for p in selectors.precios_de_lista(lista)}

    assert filas == {"Aceite": None, "Azúcar": None, "Yerba": Decimal("38500.00")}


def test_precios_de_lista_busca_y_filtra_por_tener_precio():
    lista = ListaPreciosFactory()
    yerba = ProductoFactory(nombre="Yerba 1kg", codigo="YER-1")
    ProductoFactory(nombre="Yerba 500g", codigo="YER-5")
    ProductoFactory(nombre="Azúcar", codigo="AZU")
    PrecioFactory(lista=lista, producto=yerba)

    def nombres(**filtros):
        return [p.nombre for p in selectors.precios_de_lista(lista, **filtros)]

    assert nombres(busqueda="yer") == ["Yerba 1kg", "Yerba 500g"]
    assert nombres(busqueda="azu") == ["Azúcar"]
    assert nombres(con_precio=True) == ["Yerba 1kg"]
    assert nombres(con_precio=False) == ["Azúcar", "Yerba 500g"]
    assert nombres(busqueda="yer", con_precio=False) == ["Yerba 500g"]


def test_ids_de_productos_existentes():
    producto = ProductoFactory()

    assert selectors.ids_de_productos_existentes({producto.pk, 999999}) == {producto.pk}
