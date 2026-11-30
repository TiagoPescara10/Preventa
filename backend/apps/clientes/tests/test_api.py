"""Tests de endpoints y permisos de clientes (por ahora, zonas: /api/v1/zonas/)."""

from decimal import Decimal

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.clientes import selectors
from apps.clientes.models import Zona
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import ZonaFactory

pytestmark = pytest.mark.django_db

ZONA_NORTE = {
    "nombre": "Zona Norte",
    "dias_reparto": [1, 4],
    "hora_corte": "18:00",
    "monto_minimo": "150000.00",
}


def cliente_api(rol=None):
    api = APIClient()
    if rol:
        api.force_authenticate(UsuarioFactory(rol=rol))
    return api


@pytest.fixture
def api_admin():
    return cliente_api(Rol.ADMIN)


def url_zona(zona, accion=None):
    if accion:
        return reverse(f"zona-{accion}", args=[zona.pk])
    return reverse("zona-detail", args=[zona.pk])


# --- crear --------------------------------------------------------------------


def test_admin_crea_una_zona(api_admin):
    response = api_admin.post(
        reverse("zona-list"), {**ZONA_NORTE, "dias_reparto": [4, 1]}, format="json"
    )

    assert response.status_code == 201
    esperado = {
        "nombre": "Zona Norte",
        "dias_reparto": [1, 4],
        "hora_corte": "18:00:00",
        "monto_minimo": "150000.00",
        "activo": True,
    }
    assert {campo: response.data[campo] for campo in esperado} == esperado
    assert Zona.objects.get(pk=response.data["id"]).dias_reparto == [1, 4]


@pytest.mark.parametrize("campo", ["nombre", "dias_reparto", "hora_corte", "monto_minimo"])
def test_crear_zona_exige_todos_los_campos(api_admin, campo):
    datos = {k: v for k, v in ZONA_NORTE.items() if k != campo}

    response = api_admin.post(reverse("zona-list"), datos, format="json")

    assert response.status_code == 400
    assert campo in response.data


@pytest.mark.parametrize(
    ("dias", "mensaje"),
    [
        ([], "Elegí al menos un día de reparto."),
        ([1, 1, 4], "Hay días de reparto repetidos."),
        ([6], None),  # domingo: fuera de lunes a sábado
        ([-1], None),
        (["martes"], None),
    ],
)
def test_crear_zona_valida_los_dias_de_reparto(api_admin, dias, mensaje):
    response = api_admin.post(
        reverse("zona-list"), {**ZONA_NORTE, "dias_reparto": dias}, format="json"
    )

    assert response.status_code == 400
    assert "dias_reparto" in response.data
    if mensaje:
        assert response.data["dias_reparto"] == [mensaje]
    assert not Zona.objects.exists()


def test_crear_zona_con_nombre_repetido_sin_distinguir_mayusculas(api_admin):
    ZonaFactory(nombre="Zona Norte")

    response = api_admin.post(
        reverse("zona-list"), {**ZONA_NORTE, "nombre": "  zona NORTE "}, format="json"
    )

    assert response.status_code == 400
    assert response.data["nombre"] == ["Ya existe una zona con este nombre."]


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("monto_minimo", "-1.00"),
        ("monto_minimo", "abc"),
        ("monto_minimo", "1.234"),  # más de 2 decimales
        ("hora_corte", "25:00"),
        ("nombre", "   "),
        ("nombre", "x" * 101),
    ],
)
def test_crear_zona_valida_formato(api_admin, campo, valor):
    response = api_admin.post(reverse("zona-list"), {**ZONA_NORTE, campo: valor}, format="json")

    assert response.status_code == 400
    assert campo in response.data


def test_monto_minimo_cero_es_valido(api_admin):
    response = api_admin.post(
        reverse("zona-list"), {**ZONA_NORTE, "monto_minimo": "0"}, format="json"
    )

    assert response.status_code == 201
    assert response.data["monto_minimo"] == "0.00"


# --- listar y detalle ---------------------------------------------------------


def test_listar_zonas_ordenadas_por_nombre_y_sin_paginar(api_admin):
    ZonaFactory(nombre="Zona Sur")
    ZonaFactory(nombre="Zona Norte")

    response = api_admin.get(reverse("zona-list"))

    assert response.status_code == 200
    assert [z["nombre"] for z in response.data] == ["Zona Norte", "Zona Sur"]


@pytest.mark.parametrize(
    ("activo", "esperadas"),
    [("true", ["Zona Norte"]), ("false", ["Zona Centro"]), (None, ["Zona Centro", "Zona Norte"])],
)
def test_listar_zonas_filtra_por_activo(api_admin, activo, esperadas):
    ZonaFactory(nombre="Zona Norte")
    ZonaFactory(nombre="Zona Centro", activo=False)
    params = {"activo": activo} if activo else {}

    response = api_admin.get(reverse("zona-list"), params)

    assert [z["nombre"] for z in response.data] == esperadas


def test_filtro_activo_invalido_devuelve_400(api_admin):
    assert api_admin.get(reverse("zona-list"), {"activo": "quizas"}).status_code == 400


def test_detalle_de_zona(api_admin):
    zona = ZonaFactory(nombre="Zona Norte")

    response = api_admin.get(url_zona(zona))

    assert response.status_code == 200
    assert response.data["nombre"] == "Zona Norte"


def test_detalle_de_zona_inexistente_devuelve_404(api_admin):
    assert api_admin.get(reverse("zona-detail", args=[999])).status_code == 404


# --- editar -------------------------------------------------------------------


def test_editar_zona_parcial(api_admin):
    zona = ZonaFactory(nombre="Zona Norte", monto_minimo=Decimal("150000.00"))

    response = api_admin.patch(
        url_zona(zona), {"hora_corte": "17:30", "dias_reparto": [5, 0]}, format="json"
    )

    assert response.status_code == 200
    assert response.data["hora_corte"] == "17:30:00"
    assert response.data["dias_reparto"] == [0, 5]
    assert response.data["monto_minimo"] == "150000.00"
    assert response.data["nombre"] == "Zona Norte"


def test_editar_zona_puede_conservar_su_nombre_cambiando_mayusculas(api_admin):
    zona = ZonaFactory(nombre="Zona Norte")

    response = api_admin.patch(url_zona(zona), {"nombre": "ZONA NORTE"}, format="json")

    assert response.status_code == 200
    assert response.data["nombre"] == "ZONA NORTE"


def test_editar_zona_con_nombre_de_otra_zona_devuelve_400(api_admin):
    ZonaFactory(nombre="Zona Sur")
    zona = ZonaFactory(nombre="Zona Norte")

    response = api_admin.patch(url_zona(zona), {"nombre": "zona sur"}, format="json")

    assert response.status_code == 400
    assert response.data["nombre"] == ["Ya existe una zona con este nombre."]


def test_editar_zona_sin_dias_devuelve_400(api_admin):
    zona = ZonaFactory()

    response = api_admin.patch(url_zona(zona), {"dias_reparto": []}, format="json")

    assert response.status_code == 400
    zona.refresh_from_db()
    assert zona.dias_reparto == [1, 4]


def test_zonas_no_tiene_delete_ni_put(api_admin):
    zona = ZonaFactory()

    assert api_admin.delete(url_zona(zona)).status_code == 405
    assert api_admin.put(url_zona(zona), ZONA_NORTE, format="json").status_code == 405
    assert Zona.objects.filter(pk=zona.pk, activo=True).exists()


# --- activar / desactivar (RN-09) ---------------------------------------------


def test_desactivar_y_activar_zona(api_admin):
    zona = ZonaFactory()

    response = api_admin.post(url_zona(zona, "desactivar"))
    assert response.status_code == 200
    assert response.data["activo"] is False

    response = api_admin.post(url_zona(zona, "activar"))
    assert response.status_code == 200
    assert response.data["activo"] is True


def test_rn09_desactivar_zona_con_clientes_activos_devuelve_409(api_admin, monkeypatch):
    # TODO(HU-05): reemplazar el monkeypatch por clientes activos reales de la zona.
    zona = ZonaFactory(nombre="Zona Norte")
    monkeypatch.setattr(selectors, "contar_clientes_activos", lambda z: 2)

    response = api_admin.post(url_zona(zona, "desactivar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"
    assert "Zona Norte" in response.data["detalle"]
    zona.refresh_from_db()
    assert zona.activo


# --- permisos -----------------------------------------------------------------


def test_operador_puede_listar_y_ver_zonas():
    zona = ZonaFactory()
    api = cliente_api(Rol.OPERADOR)

    assert api.get(reverse("zona-list")).status_code == 200
    assert api.get(url_zona(zona)).status_code == 200


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [("post", "list"), ("patch", "detail"), ("post", "desactivar"), ("post", "activar")],
)
def test_operador_no_puede_modificar_zonas(metodo, ruta):
    zona = ZonaFactory(nombre="Zona Norte")
    url = (
        reverse("zona-list")
        if ruta == "list"
        else url_zona(zona, None if ruta == "detail" else ruta)
    )

    response = getattr(cliente_api(Rol.OPERADOR), metodo)(url, ZONA_NORTE, format="json")

    assert response.status_code == 403
    zona.refresh_from_db()
    assert zona.activo
    assert zona.nombre == "Zona Norte"
    assert Zona.objects.count() == 1


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("get", "list"),
        ("get", "detail"),
        ("post", "list"),
        ("patch", "detail"),
        ("post", "desactivar"),
        ("post", "activar"),
    ],
)
def test_cliente_no_accede_a_zonas(metodo, ruta):
    zona = ZonaFactory()
    url = (
        reverse("zona-list")
        if ruta == "list"
        else url_zona(zona, None if ruta == "detail" else ruta)
    )

    response = getattr(cliente_api(Rol.CLIENTE), metodo)(url, ZONA_NORTE, format="json")

    assert response.status_code == 403


def test_zonas_sin_autenticacion_devuelve_401():
    assert cliente_api().get(reverse("zona-list")).status_code == 401
