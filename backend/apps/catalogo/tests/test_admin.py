"""Admin de Django de catalogo."""

import pytest
from django.urls import reverse

from apps.usuarios.models import Usuario

from .factories import CategoriaFactory, ListaPreciosFactory, PrecioFactory, ProductoFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client):
    superusuario = Usuario.objects.create_superuser(
        email="super@example.com", password="x", nombre="Super"
    )
    client.force_login(superusuario)
    return client


@pytest.mark.parametrize(
    ("factory", "vista"),
    [
        (CategoriaFactory, "categoria"),
        (ProductoFactory, "producto"),
        (ListaPreciosFactory, "listaprecios"),
    ],
)
def test_el_admin_muestra_activo_como_solo_lectura(admin_client, factory, vista):
    objeto = factory()

    response = admin_client.get(reverse(f"admin:catalogo_{vista}_change", args=[objeto.pk]))

    assert response.status_code == 200
    assert "activo" not in response.context["adminform"].form.fields


def test_el_admin_no_puede_desactivar_una_categoria(admin_client):
    # RN-09: activar y desactivar solo pasa por la API (services.desactivar_categoria).
    categoria = CategoriaFactory(nombre="Bebidas")
    ProductoFactory(categoria=categoria)

    response = admin_client.post(
        reverse("admin:catalogo_categoria_change", args=[categoria.pk]),
        {"nombre": "Bebidas editada", "activo": ""},
    )

    assert response.status_code == 302
    categoria.refresh_from_db()
    assert categoria.nombre == "Bebidas editada"
    assert categoria.activo


def test_el_admin_no_puede_desactivar_un_producto(admin_client):
    producto = ProductoFactory(codigo="GAL-001", stock_disponible=5)

    response = admin_client.post(
        reverse("admin:catalogo_producto_change", args=[producto.pk]),
        {
            "codigo": "GAL-001",
            "nombre": "Editado",
            "presentacion": producto.presentacion,
            "categoria": producto.categoria_id,
            "stock_disponible": 8,
            "activo": "",
        },
    )

    assert response.status_code == 302
    producto.refresh_from_db()
    assert producto.nombre == "Editado"
    assert producto.stock_disponible == 8
    assert producto.activo


def test_el_admin_solo_ofrece_categorias_activas(admin_client):
    activa = CategoriaFactory(nombre="Activa")
    CategoriaFactory(nombre="Inactiva", activo=False)

    response = admin_client.get(reverse("admin:catalogo_producto_add"))

    opciones = response.context["adminform"].form.fields["categoria"].queryset
    assert list(opciones) == [activa]


def test_el_admin_no_puede_desactivar_una_lista_de_precios(admin_client):
    # RN-09: activar y desactivar solo pasa por la API (services.desactivar_lista_precios).
    lista = ListaPreciosFactory(nombre="Minorista")

    response = admin_client.post(
        reverse("admin:catalogo_listaprecios_change", args=[lista.pk]),
        {"nombre": "Minorista editada", "activo": ""},
    )

    assert response.status_code == 302
    lista.refresh_from_db()
    assert lista.nombre == "Minorista editada"
    assert lista.activo


def test_el_admin_lista_los_precios(admin_client):
    precio = PrecioFactory()

    response = admin_client.get(reverse("admin:catalogo_precio_changelist"))

    assert response.status_code == 200
    assert precio in response.context["cl"].result_list
