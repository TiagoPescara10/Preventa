"""Endpoints y permisos de catalogo: /api/v1/categorias/ y /api/v1/productos/."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalogo.models import Categoria, Producto
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import CategoriaFactory, ProductoFactory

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
def api_operador():
    return cliente_api(Rol.OPERADOR)


def url_categoria(categoria, accion=None):
    if accion:
        return reverse(f"categoria-{accion}", args=[categoria.pk])
    return reverse("categoria-detail", args=[categoria.pk])


def url_producto(producto, accion=None):
    if accion:
        return reverse(f"producto-{accion}", args=[producto.pk])
    return reverse("producto-detail", args=[producto.pk])


@pytest.fixture
def categoria():
    return CategoriaFactory(nombre="Almacén")


@pytest.fixture
def body(categoria):
    return {
        "codigo": "GAL-001",
        "nombre": "Galletitas de agua",
        "presentacion": "Bulto x20",
        "categoria": categoria.pk,
    }


# === categorías ==================================================================


def test_admin_crea_una_categoria(api_admin):
    response = api_admin.post(reverse("categoria-list"), {"nombre": " Bebidas "}, format="json")

    assert response.status_code == 201
    assert response.data["nombre"] == "Bebidas"
    assert response.data["activo"] is True


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 101])
def test_crear_categoria_valida_el_nombre(api_admin, nombre):
    response = api_admin.post(reverse("categoria-list"), {"nombre": nombre}, format="json")

    assert response.status_code == 400
    assert "nombre" in response.data


def test_crear_categoria_con_nombre_repetido_sin_distinguir_mayusculas(api_admin):
    CategoriaFactory(nombre="Bebidas")

    response = api_admin.post(reverse("categoria-list"), {"nombre": " BEBIDAS "}, format="json")

    assert response.status_code == 400
    assert response.data["nombre"] == ["Ya existe una categoría con este nombre."]


def test_listar_categorias_sin_paginar_y_filtrando_por_activo(api_admin):
    CategoriaFactory(nombre="Limpieza")
    CategoriaFactory(nombre="Bebidas", activo=False)

    todas = api_admin.get(reverse("categoria-list"))
    activas = api_admin.get(reverse("categoria-list"), {"activo": "true"})

    assert [c["nombre"] for c in todas.data] == ["Bebidas", "Limpieza"]
    assert [c["nombre"] for c in activas.data] == ["Limpieza"]
    assert api_admin.get(reverse("categoria-list"), {"activo": "quizas"}).status_code == 400


def test_detalle_y_edicion_de_categoria(api_admin, categoria):
    assert api_admin.get(url_categoria(categoria)).data["nombre"] == "Almacén"

    response = api_admin.patch(url_categoria(categoria), {"nombre": "ALMACÉN"}, format="json")

    assert response.status_code == 200
    assert response.data["nombre"] == "ALMACÉN"


def test_editar_categoria_con_nombre_de_otra_devuelve_400(api_admin, categoria):
    CategoriaFactory(nombre="Bebidas")

    response = api_admin.patch(url_categoria(categoria), {"nombre": "bebidas"}, format="json")

    assert response.status_code == 400
    assert response.data["nombre"] == ["Ya existe una categoría con este nombre."]


def test_categoria_inexistente_devuelve_404(api_admin):
    assert api_admin.get(reverse("categoria-detail", args=[999])).status_code == 404


def test_categorias_no_tiene_delete_ni_put(api_admin, categoria):
    assert api_admin.delete(url_categoria(categoria)).status_code == 405
    put = api_admin.put(url_categoria(categoria), {"nombre": "X"}, format="json")
    assert put.status_code == 405
    assert Categoria.objects.filter(pk=categoria.pk, activo=True).exists()


def test_desactivar_y_activar_categoria(api_admin, categoria):
    response = api_admin.post(url_categoria(categoria, "desactivar"))
    assert response.status_code == 200
    assert response.data["activo"] is False

    response = api_admin.post(url_categoria(categoria, "activar"))
    assert response.status_code == 200
    assert response.data["activo"] is True


def test_rn09_desactivar_categoria_con_productos_activos_devuelve_409(api_admin, categoria):
    ProductoFactory.create_batch(2, categoria=categoria)

    response = api_admin.post(url_categoria(categoria, "desactivar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"
    assert "Almacén" in response.data["detalle"]
    assert "2 producto(s) activo(s)" in response.data["detalle"]
    categoria.refresh_from_db()
    assert categoria.activo


# === productos ===================================================================


def test_admin_crea_un_producto(api_admin, body, categoria):
    response = api_admin.post(
        reverse("producto-list"), {**body, "stock_disponible": 40}, format="json"
    )

    assert response.status_code == 201
    esperado = {
        "codigo": "GAL-001",
        "nombre": "Galletitas de agua",
        "presentacion": "Bulto x20",
        "categoria": {"id": categoria.pk, "nombre": "Almacén"},
        "stock_disponible": 40,
        "activo": True,
    }
    assert {campo: response.data[campo] for campo in esperado} == esperado


def test_crear_producto_sin_stock_arranca_en_cero(api_admin, body):
    response = api_admin.post(reverse("producto-list"), body, format="json")

    assert response.status_code == 201
    assert response.data["stock_disponible"] == 0


@pytest.mark.parametrize("campo", ["codigo", "nombre", "presentacion", "categoria"])
def test_crear_producto_exige_los_campos(api_admin, body, campo):
    datos = {k: v for k, v in body.items() if k != campo}

    response = api_admin.post(reverse("producto-list"), datos, format="json")

    assert response.status_code == 400
    assert campo in response.data


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("codigo", "   "),
        ("codigo", "x" * 31),
        ("nombre", "x" * 151),
        ("presentacion", ""),
        ("categoria", 999),
        ("stock_disponible", -1),
        ("stock_disponible", 2.5),
        ("stock_disponible", "diez"),
        ("stock_disponible", 2_147_483_648),
    ],
)
def test_crear_producto_valida_formato(api_admin, body, campo, valor):
    response = api_admin.post(reverse("producto-list"), {**body, campo: valor}, format="json")

    assert response.status_code == 400
    assert campo in response.data
    assert not Producto.objects.exists()


def test_crear_producto_con_codigo_repetido_sin_distinguir_mayusculas(api_admin, body):
    ProductoFactory(codigo="GAL-001")

    response = api_admin.post(
        reverse("producto-list"), {**body, "codigo": " gal-001 "}, format="json"
    )

    assert response.status_code == 400
    assert response.data["codigo"] == ["Ya existe un producto con este código."]


def test_rn09_crear_producto_en_categoria_inactiva_devuelve_400(api_admin, body):
    inactiva = CategoriaFactory(nombre="Bebidas", activo=False)

    response = api_admin.post(
        reverse("producto-list"), {**body, "categoria": inactiva.pk}, format="json"
    )

    assert response.status_code == 400
    assert response.data["categoria"] == [
        "La categoría Bebidas está inactiva: elegí una categoría activa."
    ]


def test_listar_productos_paginado(api_admin):
    ProductoFactory.create_batch(25)

    response = api_admin.get(reverse("producto-list"))

    assert response.status_code == 200
    assert response.data["count"] == 25
    assert len(response.data["results"]) == 20
    assert response.data["next"] is not None


def test_listar_productos_busca_y_filtra(api_admin, categoria):
    ProductoFactory(codigo="GAL-001", nombre="Galletitas de agua", categoria=categoria)
    ProductoFactory(codigo="GAL-002", nombre="Galletitas dulces", categoria=categoria, activo=False)
    ProductoFactory(codigo="LAV-001", nombre="Lavandina 1L")

    def nombres(**params):
        response = api_admin.get(reverse("producto-list"), params)
        assert response.status_code == 200
        return [p["nombre"] for p in response.data["results"]]

    assert nombres(search="lav-0") == ["Lavandina 1L"]
    assert nombres(search="galletitas") == ["Galletitas de agua", "Galletitas dulces"]
    assert nombres(categoria=categoria.pk) == ["Galletitas de agua", "Galletitas dulces"]
    assert nombres(categoria=categoria.pk, activo="true") == ["Galletitas de agua"]
    assert nombres(activo="false") == ["Galletitas dulces"]


@pytest.mark.parametrize("params", [{"categoria": "abc"}, {"categoria": 0}, {"activo": "x"}])
def test_filtros_invalidos_de_productos_devuelven_400(api_admin, params):
    assert api_admin.get(reverse("producto-list"), params).status_code == 400


def test_detalle_de_producto(api_admin):
    producto = ProductoFactory(nombre="Lavandina 1L")

    response = api_admin.get(url_producto(producto))

    assert response.status_code == 200
    assert response.data["nombre"] == "Lavandina 1L"
    assert api_admin.get(reverse("producto-detail", args=[999])).status_code == 404


def test_editar_producto_parcial(api_admin):
    producto = ProductoFactory(codigo="GAL-001", nombre="Viejo", stock_disponible=7)
    otra = CategoriaFactory(nombre="Galletitas")

    response = api_admin.patch(
        url_producto(producto),
        {"nombre": "Nuevo", "codigo": "gal-001", "categoria": otra.pk},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["nombre"] == "Nuevo"
    assert response.data["codigo"] == "gal-001"
    assert response.data["categoria"]["nombre"] == "Galletitas"
    assert response.data["stock_disponible"] == 7


def test_editar_producto_con_codigo_de_otro_devuelve_400(api_admin):
    ProductoFactory(codigo="LAV-001")
    producto = ProductoFactory(codigo="GAL-001")

    response = api_admin.patch(url_producto(producto), {"codigo": "lav-001"}, format="json")

    assert response.status_code == 400
    assert response.data["codigo"] == ["Ya existe un producto con este código."]


def test_editar_producto_no_cambia_el_stock(api_admin):
    producto = ProductoFactory(stock_disponible=7)

    response = api_admin.patch(url_producto(producto), {"stock_disponible": 3}, format="json")

    assert response.status_code == 400
    assert "stock_disponible" in response.data
    producto.refresh_from_db()
    assert producto.stock_disponible == 7


def test_rn09_pasar_un_producto_a_una_categoria_inactiva_devuelve_400(api_admin):
    producto = ProductoFactory()
    inactiva = CategoriaFactory(nombre="Bebidas", activo=False)

    response = api_admin.patch(url_producto(producto), {"categoria": inactiva.pk}, format="json")

    assert response.status_code == 400
    assert "Bebidas está inactiva" in response.data["categoria"][0]


def test_producto_en_categoria_inactiva_se_edita_conservandola(api_admin):
    inactiva = CategoriaFactory(activo=False)
    producto = ProductoFactory(categoria=inactiva, activo=False)

    response = api_admin.patch(
        url_producto(producto), {"nombre": "Renombrado", "categoria": inactiva.pk}, format="json"
    )

    assert response.status_code == 200
    assert response.data["nombre"] == "Renombrado"


def test_productos_no_tiene_delete_ni_put(api_admin, body):
    producto = ProductoFactory()

    assert api_admin.delete(url_producto(producto)).status_code == 405
    assert api_admin.put(url_producto(producto), body, format="json").status_code == 405
    assert Producto.objects.filter(pk=producto.pk, activo=True).exists()


def test_desactivar_y_activar_producto(api_admin):
    producto = ProductoFactory()

    response = api_admin.post(url_producto(producto, "desactivar"))
    assert response.status_code == 200
    assert response.data["activo"] is False

    response = api_admin.post(url_producto(producto, "activar"))
    assert response.status_code == 200
    assert response.data["activo"] is True


def test_rn09_activar_producto_de_categoria_inactiva_devuelve_409(api_admin):
    categoria = CategoriaFactory(nombre="Bebidas", activo=False)
    producto = ProductoFactory(nombre="Agua 2L", categoria=categoria, activo=False)

    response = api_admin.post(url_producto(producto, "activar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"
    assert "Bebidas está inactiva" in response.data["detalle"]
    producto.refresh_from_db()
    assert not producto.activo


# --- stock ----------------------------------------------------------------------


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_actualizan_el_stock(rol):
    producto = ProductoFactory(stock_disponible=50)

    response = cliente_api(rol).post(
        url_producto(producto, "stock"), {"stock_disponible": 12}, format="json"
    )

    assert response.status_code == 200
    assert response.data["stock_disponible"] == 12
    producto.refresh_from_db()
    assert producto.stock_disponible == 12


def test_stock_acepta_cero(api_operador):
    producto = ProductoFactory(stock_disponible=50)

    response = api_operador.post(
        url_producto(producto, "stock"), {"stock_disponible": 0}, format="json"
    )

    assert response.status_code == 200
    assert response.data["stock_disponible"] == 0


@pytest.mark.parametrize(
    ("valor", "mensaje"),
    [
        (-1, "El stock no puede ser negativo."),
        (2.5, "El stock tiene que ser un número entero."),
        ("diez", "El stock tiene que ser un número entero."),
        (None, None),
        (2_147_483_648, "El stock es demasiado grande."),
    ],
)
def test_stock_invalido_devuelve_400(api_operador, valor, mensaje):
    producto = ProductoFactory(stock_disponible=50)

    response = api_operador.post(
        url_producto(producto, "stock"), {"stock_disponible": valor}, format="json"
    )

    assert response.status_code == 400
    assert "stock_disponible" in response.data
    if mensaje:
        assert response.data["stock_disponible"] == [mensaje]
    producto.refresh_from_db()
    assert producto.stock_disponible == 50


def test_stock_sin_valor_devuelve_400(api_operador):
    producto = ProductoFactory()

    response = api_operador.post(url_producto(producto, "stock"), {}, format="json")

    assert response.status_code == 400
    assert "stock_disponible" in response.data


def test_stock_de_producto_inexistente_devuelve_404(api_operador):
    response = api_operador.post(
        reverse("producto-stock", args=[999]), {"stock_disponible": 1}, format="json"
    )

    assert response.status_code == 404


# --- permisos -------------------------------------------------------------------


def test_operador_lee_categorias_y_productos(api_operador, categoria):
    producto = ProductoFactory(categoria=categoria)

    assert api_operador.get(reverse("categoria-list")).status_code == 200
    assert api_operador.get(url_categoria(categoria)).status_code == 200
    assert api_operador.get(reverse("producto-list")).status_code == 200
    assert api_operador.get(url_producto(producto)).status_code == 200


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [("post", "list"), ("patch", "detail"), ("post", "desactivar"), ("post", "activar")],
)
def test_operador_no_modifica_productos(api_operador, body, metodo, ruta):
    producto = ProductoFactory(nombre="Original", stock_disponible=5)
    url = (
        reverse("producto-list")
        if ruta == "list"
        else url_producto(producto, None if ruta == "detail" else ruta)
    )

    response = getattr(api_operador, metodo)(
        url, {**body, "codigo": "OTRO", "stock_disponible": 99}, format="json"
    )

    assert response.status_code == 403
    producto.refresh_from_db()
    assert producto.nombre == "Original"
    assert producto.stock_disponible == 5
    assert producto.activo
    assert Producto.objects.count() == 1


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [("post", "list"), ("patch", "detail"), ("post", "desactivar"), ("post", "activar")],
)
def test_operador_no_modifica_categorias(api_operador, categoria, metodo, ruta):
    url = (
        reverse("categoria-list")
        if ruta == "list"
        else url_categoria(categoria, None if ruta == "detail" else ruta)
    )

    response = getattr(api_operador, metodo)(url, {"nombre": "Otra"}, format="json")

    assert response.status_code == 403
    categoria.refresh_from_db()
    assert categoria.nombre == "Almacén"
    assert categoria.activo
    assert Categoria.objects.count() == 1


@pytest.mark.parametrize(
    ("metodo", "nombre_url", "con_id"),
    [
        ("get", "categoria-list", False),
        ("get", "categoria-detail", True),
        ("post", "categoria-list", False),
        ("get", "producto-list", False),
        ("get", "producto-detail", True),
        ("post", "producto-list", False),
        ("patch", "producto-detail", True),
        ("post", "producto-stock", True),
        ("post", "producto-desactivar", True),
    ],
)
def test_cliente_no_accede_a_categorias_ni_productos(metodo, nombre_url, con_id):
    producto = ProductoFactory(stock_disponible=5)
    objeto = producto.categoria if nombre_url.startswith("categoria") else producto
    url = reverse(nombre_url, args=[objeto.pk] if con_id else [])

    response = getattr(cliente_api(Rol.CLIENTE), metodo)(
        url, {"stock_disponible": 99, "nombre": "X"}, format="json"
    )

    assert response.status_code == 403
    producto.refresh_from_db()
    assert producto.stock_disponible == 5


def test_sin_autenticacion_devuelve_401(body):
    producto = ProductoFactory()
    api = cliente_api()

    assert api.get(reverse("categoria-list")).status_code == 401
    assert api.get(reverse("producto-list")).status_code == 401
    assert (
        api.post(
            url_producto(producto, "stock"), {"stock_disponible": 1}, format="json"
        ).status_code
        == 401
    )
