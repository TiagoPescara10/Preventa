"""Endpoints del catálogo: /api/v1/catalogo/ y /api/v1/catalogo/categorias/ (HU-08)."""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalogo.models import ListaPrecios
from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios.models import Rol, Usuario
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import CategoriaFactory, ListaPreciosFactory, PrecioFactory, ProductoFactory

pytestmark = pytest.mark.django_db

URL = reverse("catalogo-list")
URL_CATEGORIAS = reverse("catalogo-categorias")
URL_LISTAS = reverse("catalogo-listas")


@pytest.fixture
def minorista():
    return ListaPreciosFactory(nombre="Minorista")


@pytest.fixture
def mayorista():
    return ListaPreciosFactory(nombre="Mayorista")


@pytest.fixture
def catalogo(minorista, mayorista):
    """Yerba y Aceite en las dos listas con precios distintos; Fideos solo en Mayorista."""
    almacen = CategoriaFactory(nombre="Almacén")
    yerba = ProductoFactory(
        codigo="YER-1", nombre="Yerba 1kg", categoria=almacen, stock_disponible=12
    )
    aceite = ProductoFactory(
        codigo="ACE-1", nombre="Aceite 900ml", categoria=almacen, stock_disponible=0
    )
    fideos = ProductoFactory(codigo="FID-1", nombre="Fideos", categoria=almacen)
    PrecioFactory(lista=minorista, producto=yerba, precio=Decimal("38500.00"))
    PrecioFactory(lista=minorista, producto=aceite, precio=Decimal("2000.00"))
    PrecioFactory(lista=mayorista, producto=yerba, precio=Decimal("35000.00"))
    PrecioFactory(lista=mayorista, producto=aceite, precio=Decimal("1800.00"))
    PrecioFactory(lista=mayorista, producto=fideos, precio=Decimal("900.00"))
    return {"yerba": yerba, "aceite": aceite, "fideos": fideos, "almacen": almacen}


def api_de(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


@pytest.fixture
def api_cliente(minorista):
    """Usuario CLIENTE de un comercio con lista Minorista."""
    return api_de(UsuarioFactory(rol=Rol.CLIENTE, cliente=ClienteFactory(lista_precios=minorista)))


def precios(response):
    return {p["nombre"]: p["precio"] for p in response.data["results"]}


# --- CLIENTE --------------------------------------------------------------------


def test_rn05_el_cliente_ve_los_precios_de_su_lista(api_cliente, catalogo):
    response = api_cliente.get(URL)

    assert response.status_code == 200
    assert precios(response) == {"Aceite 900ml": "2000.00", "Yerba 1kg": "38500.00"}


def test_rn12_el_cliente_no_puede_forzar_otra_lista(api_cliente, catalogo, mayorista):
    response = api_cliente.get(URL, {"lista": mayorista.pk})

    assert response.status_code == 200
    # Sigue viendo Minorista: sin Fideos y con los precios de su lista.
    assert precios(response) == {"Aceite 900ml": "2000.00", "Yerba 1kg": "38500.00"}

    categorias = api_cliente.get(URL_CATEGORIAS, {"lista": mayorista.pk})
    assert categorias.status_code == 200


def test_el_cliente_con_lista_inexistente_en_el_parametro_igual_ve_la_suya(api_cliente, catalogo):
    response = api_cliente.get(URL, {"lista": "99999"})

    assert response.status_code == 200
    assert len(response.data["results"]) == 2


def test_el_cliente_ve_si_hay_stock_pero_no_la_cantidad(api_cliente, catalogo):
    response = api_cliente.get(URL)

    yerba, aceite = (
        next(p for p in response.data["results"] if p["nombre"] == nombre)
        for nombre in ("Yerba 1kg", "Aceite 900ml")
    )
    assert yerba == {
        "id": catalogo["yerba"].pk,
        "codigo": "YER-1",
        "nombre": "Yerba 1kg",
        "presentacion": "Bulto x10",
        "categoria": {"id": catalogo["almacen"].pk, "nombre": "Almacén"},
        "precio": "38500.00",
        "hay_stock": True,
    }
    assert aceite["hay_stock"] is False
    assert all("stock_disponible" not in p for p in response.data["results"])


@pytest.mark.parametrize(
    ("comercio", "lista", "mensaje"),
    [
        (False, True, "Tu comercio Doña Rosa está inactivo"),
        (True, False, "Tu lista de precios está inactiva"),
    ],
)
def test_rn09_cliente_con_comercio_o_lista_inactivos_recibe_403(
    minorista, catalogo, comercio, lista, mensaje
):
    cliente = ClienteFactory(nombre_fantasia="Doña Rosa", lista_precios=minorista)
    usuario = UsuarioFactory(rol=Rol.CLIENTE, cliente=cliente)
    # Se fuerza el estado (update) porque RN-09 no deja llegar a lista inactiva con
    # comercio activo por la API.
    Cliente.objects.filter(pk=cliente.pk).update(activo=comercio)
    ListaPrecios.objects.filter(pk=minorista.pk).update(activo=lista)
    # Como en un request real, el usuario se lee de la base con su estado actual.
    api = api_de(Usuario.objects.get(pk=usuario.pk))

    for url in (URL, URL_CATEGORIAS):
        response = api.get(url)
        assert response.status_code == 403
        assert response.data["codigo"] == "RN-09"
        assert mensaje in response.data["detalle"]


# --- ADMIN y OPERADOR -----------------------------------------------------------


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_eligen_la_lista_y_ven_la_cantidad(rol, catalogo, mayorista):
    response = api_de(UsuarioFactory(rol=rol)).get(URL, {"lista": mayorista.pk})

    assert response.status_code == 200
    assert precios(response) == {
        "Aceite 900ml": "1800.00",
        "Fideos": "900.00",
        "Yerba 1kg": "35000.00",
    }
    yerba = next(p for p in response.data["results"] if p["nombre"] == "Yerba 1kg")
    assert yerba["stock_disponible"] == 12
    assert yerba["hay_stock"] is True


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
@pytest.mark.parametrize(
    ("params", "mensaje"),
    [
        ({}, "Elegí una lista de precios."),
        ({"lista": "99999"}, "La lista de precios elegida no existe."),
        ({"lista": "abc"}, "La lista de precios elegida no existe."),
    ],
)
def test_admin_y_operador_sin_lista_valida_reciben_400(rol, params, mensaje):
    api = api_de(UsuarioFactory(rol=rol))

    for url in (URL, URL_CATEGORIAS):
        response = api.get(url, params)
        assert response.status_code == 400
        assert response.data == {"lista": [mensaje]}


def test_admin_puede_ver_una_lista_inactiva(catalogo, minorista):
    minorista.desactivar()
    response = api_de(UsuarioFactory(rol=Rol.ADMIN)).get(URL, {"lista": minorista.pk})

    assert response.status_code == 200
    assert len(response.data["results"]) == 2


# --- filtros y paginación -------------------------------------------------------


def test_rn05_rn09_filtra_sin_precio_inactivos_y_categoria_inactiva(api_cliente, minorista):
    activa = CategoriaFactory(nombre="Activa")
    inactiva = CategoriaFactory(nombre="Inactiva", activo=False)
    PrecioFactory(lista=minorista, producto=ProductoFactory(nombre="Visible", categoria=activa))
    ProductoFactory(nombre="Sin precio", categoria=activa)
    PrecioFactory(
        lista=minorista,
        producto=ProductoFactory(nombre="Inactivo", categoria=activa, activo=False),
    )
    oculto = ProductoFactory(nombre="De categoría inactiva", categoria=inactiva)
    PrecioFactory(lista=minorista, producto=oculto)
    PrecioFactory(producto=ProductoFactory(nombre="De otra lista", categoria=activa))

    response = api_cliente.get(URL)

    assert [p["nombre"] for p in response.data["results"]] == ["Visible"]
    assert response.data["count"] == 1


def test_busqueda_por_nombre_o_codigo_categoria_y_solo_con_stock(api_cliente, catalogo, minorista):
    bebidas = CategoriaFactory(nombre="Bebidas")
    agua = ProductoFactory(codigo="AGU-1", nombre="Agua 2L", categoria=bebidas)
    PrecioFactory(lista=minorista, producto=agua)

    def nombres(**params):
        return [p["nombre"] for p in api_cliente.get(URL, params).data["results"]]

    assert nombres(search="YERBA") == ["Yerba 1kg"]
    assert nombres(search="ace-1") == ["Aceite 900ml"]
    assert nombres(categoria=bebidas.pk) == ["Agua 2L"]
    assert nombres(con_stock="true") == ["Agua 2L", "Yerba 1kg"]
    assert nombres(con_stock="false") == ["Aceite 900ml", "Agua 2L", "Yerba 1kg"]


def test_esta_paginado_de_a_20(api_cliente, minorista):
    for i in range(25):
        PrecioFactory(lista=minorista, producto=ProductoFactory(nombre=f"Producto {i:02d}"))

    primera = api_cliente.get(URL)
    segunda = api_cliente.get(URL, {"page": 2})

    assert primera.data["count"] == 25
    assert len(primera.data["results"]) == 20
    assert primera.data["next"]
    assert [p["nombre"] for p in segunda.data["results"]] == [
        f"Producto {i:02d}" for i in range(20, 25)
    ]


def test_filtros_invalidos_dan_400(api_cliente):
    response = api_cliente.get(URL, {"categoria": "0", "con_stock": "quizas"})

    assert response.status_code == 400
    assert set(response.data) == {"categoria", "con_stock"}


# --- categorías del catálogo ----------------------------------------------------


def test_categorias_del_catalogo_del_cliente(api_cliente, catalogo, mayorista):
    solo_mayorista = CategoriaFactory(nombre="Pastas")
    PrecioFactory(lista=mayorista, producto=ProductoFactory(categoria=solo_mayorista))
    CategoriaFactory(nombre="Vacía")

    response = api_cliente.get(URL_CATEGORIAS)

    assert response.status_code == 200
    assert response.data == [{"id": catalogo["almacen"].pk, "nombre": "Almacén"}]


def test_categorias_del_catalogo_de_la_lista_elegida(catalogo, mayorista):
    pastas = CategoriaFactory(nombre="Pastas")
    PrecioFactory(lista=mayorista, producto=ProductoFactory(categoria=pastas))

    response = api_de(UsuarioFactory(rol=Rol.OPERADOR)).get(URL_CATEGORIAS, {"lista": mayorista.pk})

    assert [c["nombre"] for c in response.data] == ["Almacén", "Pastas"]


# --- listas para elegir ---------------------------------------------------------


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_ven_todas_las_listas_para_elegir(rol, minorista, mayorista):
    inactiva = ListaPreciosFactory(nombre="Vieja", activo=False)

    response = api_de(UsuarioFactory(rol=rol)).get(URL_LISTAS)

    assert response.status_code == 200
    assert response.data == [
        {"id": mayorista.pk, "nombre": "Mayorista", "activo": True},
        {"id": minorista.pk, "nombre": "Minorista", "activo": True},
        {"id": inactiva.pk, "nombre": "Vieja", "activo": False},
    ]


def test_el_cliente_no_elige_lista(api_cliente):
    assert api_cliente.get(URL_LISTAS).status_code == 403
