"""Admin de Django de usuarios: el campo cliente solo ofrece comercios activos (RN-09)."""

import pytest
from django.urls import reverse

from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios.models import Rol, Usuario

from .factories import UsuarioFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client):
    superusuario = Usuario.objects.create_superuser(
        email="super@example.com", password="x", nombre="Super"
    )
    client.force_login(superusuario)
    return client


def datos_alta(cliente):
    return {
        "email": "nuevo@example.com",
        "nombre": "Nuevo",
        "rol": Rol.CLIENTE,
        "cliente": cliente.pk,
        "password1": "Distribuidora-Cordoba-2026",
        "password2": "Distribuidora-Cordoba-2026",
    }


def datos_edicion(usuario, **cambios):
    return {
        "email": usuario.email,
        "nombre": usuario.nombre,
        "rol": usuario.rol,
        "cliente": usuario.cliente_id or "",
        "is_active": "on",
        "last_login_0": "",
        "last_login_1": "",
        "date_joined_0": "2026-11-01",
        "date_joined_1": "10:00:00",
        **cambios,
    }


def test_el_alta_solo_ofrece_comercios_activos(admin_client):
    activo = ClienteFactory()
    ClienteFactory(activo=False)

    response = admin_client.get(reverse("admin:usuarios_usuario_add"))

    assert list(response.context["adminform"].form.fields["cliente"].queryset) == [activo]


def test_el_alta_rechaza_un_comercio_inactivo(admin_client):
    response = admin_client.post(
        reverse("admin:usuarios_usuario_add"), datos_alta(ClienteFactory(activo=False))
    )

    assert response.status_code == 200
    assert "cliente" in response.context["adminform"].form.errors
    assert not Usuario.objects.filter(email="nuevo@example.com").exists()


def test_el_alta_con_comercio_activo_funciona(admin_client):
    comercio = ClienteFactory()

    response = admin_client.post(reverse("admin:usuarios_usuario_add"), datos_alta(comercio))

    assert response.status_code == 302
    assert Usuario.objects.get(email="nuevo@example.com").cliente == comercio


def test_la_edicion_no_permite_pasar_a_un_comercio_inactivo(admin_client):
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    original = usuario.cliente

    response = admin_client.post(
        reverse("admin:usuarios_usuario_change", args=[usuario.pk]),
        datos_edicion(usuario, cliente=ClienteFactory(activo=False).pk),
    )

    assert response.status_code == 200
    assert "cliente" in response.context["adminform"].form.errors
    usuario.refresh_from_db()
    assert usuario.cliente == original


def test_la_edicion_conserva_el_comercio_actual_aunque_este_inactivo(admin_client):
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    usuario.cliente.desactivar()

    response = admin_client.post(
        reverse("admin:usuarios_usuario_change", args=[usuario.pk]),
        datos_edicion(usuario, nombre="Otro nombre"),
    )

    assert response.status_code == 302, response.context["adminform"].form.errors
    usuario.refresh_from_db()
    assert usuario.nombre == "Otro nombre"


def test_el_autocompletado_del_usuario_solo_sugiere_comercios_activos(admin_client):
    activo = ClienteFactory(nombre_fantasia="Almacén Activo")
    ClienteFactory(nombre_fantasia="Almacén Inactivo", activo=False)

    response = admin_client.get(
        reverse("admin:autocomplete"),
        {
            "app_label": "usuarios",
            "model_name": "usuario",
            "field_name": "cliente",
            "term": "Almacén",
        },
    )

    assert response.status_code == 200
    assert [r["id"] for r in response.json()["results"]] == [str(activo.pk)]
