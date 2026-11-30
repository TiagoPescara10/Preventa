"""Endpoints y permisos de listas de precios: /api/v1/listas-precios/ (HU-07)."""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalogo.models import ListaPrecios, Precio
from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import ListaPreciosFactory, PrecioFactory, ProductoFactory

pytestmark = pytest.mark.django_db


def cliente_api(rol=None):
    api = APIClient()
    if rol:
        api.force_authenticate(UsuarioFactory(rol=rol))
    return api


@pytest.fixture
def api_admin():
    return cliente_api(Rol.ADMIN)


@pytest.fixture
def lista():
    return ListaPreciosFactory(nombre="Minorista")


def url_lista(lista, accion=None):
    if accion:
        return reverse(f"lista-precios-{accion}", args=[lista.pk])
    return reverse("lista-precios-detail", args=[lista.pk])


def precios_de(lista):
    return dict(Precio.objects.filter(lista=lista).values_list("producto__codigo", "precio"))


# === listas ======================================================================


def test_admin_crea_una_lista(api_admin):
    response = api_admin.post(
        reverse("lista-precios-list"), {"nombre": " Mayorista "}, format="json"
    )

    assert response.status_code == 201
    assert response.data["nombre"] == "Mayorista"
    assert response.data["activo"] is True


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 101])
def test_crear_lista_valida_el_nombre(api_admin, nombre):
    response = api_admin.post(reverse("lista-precios-list"), {"nombre": nombre}, format="json")

    assert response.status_code == 400
    assert "nombre" in response.data


def test_crear_lista_con_nombre_repetido_sin_distinguir_mayusculas(api_admin, lista):
    response = api_admin.post(reverse("lista-precios-list"), {"nombre": "MINORISTA"}, format="json")

    assert response.status_code == 400
    assert response.data["nombre"] == ["Ya existe una lista de precios con este nombre."]


def test_listar_listas_sin_paginar_y_filtrando_por_activo(api_admin):
    ListaPreciosFactory(nombre="Minorista")
    ListaPreciosFactory(nombre="Mayorista", activo=False)

    todas = api_admin.get(reverse("lista-precios-list"))
    inactivas = api_admin.get(reverse("lista-precios-list"), {"activo": "false"})

    assert [x["nombre"] for x in todas.data] == ["Mayorista", "Minorista"]
    assert [x["nombre"] for x in inactivas.data] == ["Mayorista"]
    assert api_admin.get(reverse("lista-precios-list"), {"activo": "x"}).status_code == 400


def test_detalle_y_edicion_de_lista(api_admin, lista):
    ListaPreciosFactory(nombre="Mayorista")
    assert api_admin.get(url_lista(lista)).data["nombre"] == "Minorista"

    repetido = api_admin.patch(url_lista(lista), {"nombre": "mayorista"}, format="json")
    propio = api_admin.patch(url_lista(lista), {"nombre": "MINORISTA"}, format="json")

    assert repetido.status_code == 400
    assert propio.status_code == 200
    assert propio.data["nombre"] == "MINORISTA"


def test_lista_inexistente_devuelve_404(api_admin):
    assert api_admin.get(reverse("lista-precios-detail", args=[999])).status_code == 404
    assert api_admin.get(reverse("lista-precios-precios", args=[999])).status_code == 404


def test_listas_no_tiene_delete_ni_put(api_admin, lista):
    assert api_admin.delete(url_lista(lista)).status_code == 405
    put = api_admin.put(url_lista(lista), {"nombre": "X"}, format="json")
    assert put.status_code == 405
    assert ListaPrecios.objects.filter(pk=lista.pk, activo=True).exists()


def test_desactivar_y_activar_lista(api_admin, lista):
    response = api_admin.post(url_lista(lista, "desactivar"))
    assert response.status_code == 200
    assert response.data["activo"] is False

    response = api_admin.post(url_lista(lista, "activar"))
    assert response.status_code == 200
    assert response.data["activo"] is True


def test_rn09_desactivar_lista_con_clientes_activos_devuelve_409(api_admin, lista):
    ClienteFactory.create_batch(3, lista_precios=lista)

    response = api_admin.post(url_lista(lista, "desactivar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"
    assert "Minorista" in response.data["detalle"]
    assert "3 cliente(s) activo(s)" in response.data["detalle"]
    lista.refresh_from_db()
    assert lista.activo


# === precios de una lista: listado ===============================================


def test_precios_incluye_productos_sin_precio(api_admin, lista):
    yerba = ProductoFactory(codigo="YER-1", nombre="Yerba 1kg")
    ProductoFactory(codigo="AZU-1", nombre="Azúcar 1kg")
    PrecioFactory(lista=lista, producto=yerba, precio=Decimal("38500.00"))

    response = api_admin.get(url_lista(lista, "precios"))

    assert response.status_code == 200
    assert response.data["count"] == 2
    filas = {f["producto"]["codigo"]: f["precio"] for f in response.data["results"]}
    assert filas == {"YER-1": "38500.00", "AZU-1": None}
    producto = response.data["results"][1]["producto"]
    assert set(producto) >= {"id", "codigo", "nombre", "presentacion", "categoria", "activo"}


def test_precios_paginado(api_admin, lista):
    ProductoFactory.create_batch(25)

    response = api_admin.get(url_lista(lista, "precios"))

    assert response.data["count"] == 25
    assert len(response.data["results"]) == 20
    assert response.data["next"] is not None


def test_precios_busca_por_producto_y_filtra_por_tener_precio(api_admin, lista):
    yerba = ProductoFactory(codigo="YER-1", nombre="Yerba 1kg")
    ProductoFactory(codigo="YER-5", nombre="Yerba 500g")
    ProductoFactory(codigo="AZU-1", nombre="Azúcar 1kg")
    PrecioFactory(lista=lista, producto=yerba)

    def codigos(**params):
        response = api_admin.get(url_lista(lista, "precios"), params)
        assert response.status_code == 200
        return [f["producto"]["codigo"] for f in response.data["results"]]

    assert codigos(search="yerba") == ["YER-1", "YER-5"]
    assert codigos(search="azu-1") == ["AZU-1"]
    assert codigos(con_precio="true") == ["YER-1"]
    assert codigos(con_precio="false", search="yer") == ["YER-5"]
    assert api_admin.get(url_lista(lista, "precios"), {"con_precio": "x"}).status_code == 400


# === precios de una lista: edición masiva ========================================


def guardar(api, lista, items):
    return api.patch(url_lista(lista, "precios"), {"precios": items}, format="json")


def test_guardar_varios_precios(api_admin, lista):
    yerba = ProductoFactory(codigo="YER")
    azucar = ProductoFactory(codigo="AZU")
    aceite = ProductoFactory(codigo="ACE")
    harina = ProductoFactory(codigo="HAR")
    PrecioFactory(lista=lista, producto=azucar, precio=Decimal("1000.00"))
    PrecioFactory(lista=lista, producto=aceite, precio=Decimal("2000.00"))
    PrecioFactory(lista=lista, producto=harina, precio=Decimal("900.00"))

    response = guardar(
        api_admin,
        lista,
        [
            {"producto": yerba.pk, "precio": "38500.5"},
            {"producto": azucar.pk, "precio": 1100},
            {"producto": aceite.pk, "precio": None},
            {"producto": harina.pk, "precio": "  "},
        ],
    )

    assert response.status_code == 200
    assert response.data == {"guardados": 2, "quitados": 2}
    assert precios_de(lista) == {"YER": Decimal("38500.50"), "AZU": Decimal("1100.00")}


@pytest.mark.parametrize(
    ("precio", "mensaje"),
    [
        ("0", "El precio tiene que ser mayor a 0."),
        ("-5", "El precio tiene que ser mayor a 0."),
        ("10.999", "El precio puede tener hasta 2 decimales."),
        ("abc", "Ingresá un precio válido."),
        ("12345678901.00", "El precio es demasiado grande."),
    ],
)
def test_guardar_precios_indica_que_item_fallo_y_no_guarda_ninguno(
    api_admin, lista, precio, mensaje
):
    yerba = ProductoFactory(codigo="YER")
    azucar = ProductoFactory(codigo="AZU")
    aceite = ProductoFactory(codigo="ACE")
    PrecioFactory(lista=lista, producto=aceite, precio=Decimal("2000.00"))

    response = guardar(
        api_admin,
        lista,
        [
            {"producto": yerba.pk, "precio": "100.00"},
            {"producto": aceite.pk, "precio": None},
            {"producto": azucar.pk, "precio": precio},
        ],
    )

    assert response.status_code == 400
    # Solo el ítem que falló, por su posición en el pedido.
    assert response.json() == {"precios": {"2": {"precio": [mensaje]}}}
    # Atómico: ni el precio nuevo ni la baja se aplicaron.
    assert precios_de(lista) == {"ACE": Decimal("2000.00")}


def test_guardar_precios_con_producto_inexistente_o_repetido(api_admin, lista):
    yerba = ProductoFactory()

    response = guardar(
        api_admin,
        lista,
        [
            {"producto": yerba.pk, "precio": "100"},
            {"producto": 999999, "precio": "100"},
            {"producto": yerba.pk, "precio": "120"},
        ],
    )

    assert response.status_code == 400
    assert response.json() == {
        "precios": {
            "1": {"producto": ["El producto no existe."]},
            "2": {"producto": ["El producto está repetido en el pedido."]},
        }
    }
    assert not Precio.objects.exists()


@pytest.mark.parametrize(
    "body",
    [{}, {"precios": []}, {"precios": "x"}, {"precios": [{"precio": "10"}]}],
)
def test_guardar_precios_con_body_invalido_devuelve_400(api_admin, lista, body):
    response = api_admin.patch(url_lista(lista, "precios"), body, format="json")

    assert response.status_code == 400
    assert "precios" in response.data


def test_guardar_precios_en_una_lista_inactiva_se_puede(api_admin):
    # El admin puede preparar una lista antes de activarla.
    lista = ListaPreciosFactory(activo=False)
    producto = ProductoFactory(codigo="YER")

    response = guardar(api_admin, lista, [{"producto": producto.pk, "precio": "10"}])

    assert response.status_code == 200
    assert precios_de(lista) == {"YER": Decimal("10.00")}


# === permisos ====================================================================


@pytest.mark.parametrize("rol", [Rol.OPERADOR, Rol.CLIENTE])
@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("get", "list"),
        ("post", "list"),
        ("get", "detail"),
        ("patch", "detail"),
        ("post", "desactivar"),
        ("post", "activar"),
        ("get", "precios"),
        ("patch", "precios"),
    ],
)
def test_solo_admin_accede_a_listas_y_precios(rol, metodo, ruta):
    lista = ListaPreciosFactory(nombre="Minorista")
    producto = ProductoFactory()
    url = (
        reverse("lista-precios-list")
        if ruta == "list"
        else url_lista(lista, None if ruta == "detail" else ruta)
    )
    body = {"nombre": "Otra", "precios": [{"producto": producto.pk, "precio": "10"}]}

    response = getattr(cliente_api(rol), metodo)(url, body, format="json")

    assert response.status_code == 403
    lista.refresh_from_db()
    assert lista.nombre == "Minorista"
    assert lista.activo
    assert not Precio.objects.exists()
    assert not ListaPrecios.objects.filter(nombre="Otra").exists()


def test_listas_sin_autenticacion_devuelve_401(lista):
    assert cliente_api().get(reverse("lista-precios-list")).status_code == 401
    assert cliente_api().get(url_lista(lista, "precios")).status_code == 401
