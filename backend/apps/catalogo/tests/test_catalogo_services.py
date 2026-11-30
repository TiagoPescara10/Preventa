"""Selector del catálogo y elección de la lista (HU-08, RN-05, RN-09, RN-12)."""

from decimal import Decimal

import pytest

from apps.catalogo import selectors, services
from apps.catalogo.models import ListaPrecios
from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory
from core.exceptions import AccesoDenegadoError

from .factories import CategoriaFactory, ListaPreciosFactory, PrecioFactory, ProductoFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def minorista():
    return ListaPreciosFactory(nombre="Minorista")


@pytest.fixture
def mayorista():
    return ListaPreciosFactory(nombre="Mayorista")


def nombres(productos):
    return [p.nombre for p in productos]


# --- selector -------------------------------------------------------------------


def test_rn05_el_catalogo_filtra_productos_sin_precio_en_la_lista(minorista, mayorista):
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Yerba"))
    ProductoFactory(nombre="Sin precio en ninguna")
    PrecioFactory(lista=mayorista, producto=ProductoFactory(nombre="Solo en Mayorista"))

    assert nombres(selectors.catalogo(minorista)) == ["Yerba"]


def test_rn05_cada_producto_trae_el_precio_de_esa_lista(minorista, mayorista):
    yerba = ProductoFactory(nombre="Yerba")
    PrecioFactory(lista=minorista, producto=yerba, precio=Decimal("38500.00"))
    PrecioFactory(lista=mayorista, producto=yerba, precio=Decimal("35000.00"))

    [en_minorista] = selectors.catalogo(minorista)
    [en_mayorista] = selectors.catalogo(mayorista)

    assert en_minorista.precio_en_lista == Decimal("38500.00")
    assert en_mayorista.precio_en_lista == Decimal("35000.00")


def test_rn09_el_catalogo_excluye_productos_inactivos(minorista):
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Activo"))
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Inactivo", activo=False))

    assert nombres(selectors.catalogo(minorista)) == ["Activo"]


def test_rn09_el_catalogo_excluye_productos_de_categoria_inactiva(minorista):
    inactiva = CategoriaFactory(activo=False)
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Visible"))
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Oculto", categoria=inactiva))

    assert nombres(selectors.catalogo(minorista)) == ["Visible"]


def test_busqueda_categoria_y_solo_con_stock(minorista):
    bebidas = CategoriaFactory(nombre="Bebidas")
    for nombre, codigo, categoria, stock in [
        ("Yerba Playadito", "YER-1", None, 10),
        ("Yerba Rosamonte", "YER-2", None, 0),
        ("Agua 2L", "AGU-1", bebidas, 5),
    ]:
        extra = {"categoria": categoria} if categoria else {}
        producto = ProductoFactory(nombre=nombre, codigo=codigo, stock_disponible=stock, **extra)
        PrecioFactory(lista=minorista, producto=producto)

    assert nombres(selectors.catalogo(minorista, busqueda="yerba")) == [
        "Yerba Playadito",
        "Yerba Rosamonte",
    ]
    assert nombres(selectors.catalogo(minorista, busqueda="agu-1")) == ["Agua 2L"]
    assert nombres(selectors.catalogo(minorista, categoria_id=bebidas.pk)) == ["Agua 2L"]
    assert nombres(selectors.catalogo(minorista, solo_con_stock=True)) == [
        "Agua 2L",
        "Yerba Playadito",
    ]


def test_categorias_del_catalogo_solo_con_productos_visibles(minorista, mayorista):
    con_producto = CategoriaFactory(nombre="Almacén")
    PrecioFactory(lista=minorista, producto=ProductoFactory(categoria=con_producto))
    PrecioFactory(lista=minorista, producto=ProductoFactory(categoria=con_producto))
    CategoriaFactory(nombre="Vacía")
    solo_inactivos = CategoriaFactory(nombre="Solo inactivos")
    PrecioFactory(lista=minorista, producto=ProductoFactory(categoria=solo_inactivos, activo=False))
    de_otra_lista = CategoriaFactory(nombre="De otra lista")
    PrecioFactory(lista=mayorista, producto=ProductoFactory(categoria=de_otra_lista))

    assert [c.nombre for c in selectors.categorias_del_catalogo(minorista)] == ["Almacén"]


# --- qué lista se usa -----------------------------------------------------------


def test_rn12_el_cliente_siempre_usa_la_lista_de_su_comercio(minorista, mayorista):
    usuario = UsuarioFactory(rol=Rol.CLIENTE, cliente=ClienteFactory(lista_precios=minorista))

    assert services.lista_del_catalogo(usuario=usuario, lista=mayorista) == minorista
    assert services.lista_del_catalogo(usuario=usuario) == minorista


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_usan_la_lista_elegida_aunque_este_inactiva(rol):
    inactiva = ListaPreciosFactory(activo=False)
    usuario = UsuarioFactory(rol=rol)

    assert services.lista_del_catalogo(usuario=usuario, lista=inactiva) == inactiva


def test_rn09_cliente_de_comercio_inactivo_recibe_403(minorista):
    usuario = UsuarioFactory(
        rol=Rol.CLIENTE,
        cliente=ClienteFactory(nombre_fantasia="Doña Rosa", lista_precios=minorista, activo=False),
    )

    with pytest.raises(AccesoDenegadoError) as error:
        services.lista_del_catalogo(usuario=usuario)

    assert error.value.codigo == "RN-09"
    assert "Tu comercio Doña Rosa está inactivo" in error.value.detalle


def test_rn09_cliente_con_lista_inactiva_recibe_403(minorista):
    usuario = UsuarioFactory(rol=Rol.CLIENTE, cliente=ClienteFactory(lista_precios=minorista))
    # RN-09 impide llegar a este estado por la API; se fuerza para cubrir la defensa.
    ListaPrecios.objects.filter(pk=minorista.pk).update(activo=False)
    usuario.cliente.refresh_from_db()
    usuario.cliente.lista_precios.refresh_from_db()

    with pytest.raises(AccesoDenegadoError, match="Tu lista de precios está inactiva"):
        services.lista_del_catalogo(usuario=usuario)
