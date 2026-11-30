"""Endpoints y permisos de clientes (/api/v1/clientes/)."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalogo.tests.factories import ListaPreciosFactory
from apps.clientes.models import Cliente
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import ClienteFactory, ZonaFactory

pytestmark = pytest.mark.django_db


def cliente_api(usuario=None):
    api = APIClient()
    if usuario:
        api.force_authenticate(usuario)
    return api


@pytest.fixture
def api_admin():
    return cliente_api(UsuarioFactory(rol=Rol.ADMIN))


@pytest.fixture
def zona():
    return ZonaFactory(nombre="Zona Norte")


@pytest.fixture
def lista():
    return ListaPreciosFactory(nombre="Minorista")


@pytest.fixture
def body(zona, lista):
    return {
        "razon_social": "Rosa Gómez S.R.L.",
        "nombre_fantasia": "Almacén Doña Rosa",
        "cuit": "30712345671",
        "direccion": "San Martín 450",
        "localidad": "Villa María",
        "telefono": "0353 452-1234",
        "zona": zona.pk,
        "lista_precios": lista.pk,
    }


def url_cliente(cliente, accion=None):
    if accion:
        return reverse(f"cliente-{accion}", args=[cliente.pk])
    return reverse("cliente-detail", args=[cliente.pk])


# --- crear ----------------------------------------------------------------------


def test_admin_crea_un_cliente_con_el_cuit_normalizado(api_admin, body, zona):
    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 201
    assert response.data["cuit"] == "30-71234567-1"
    assert response.data["nombre_fantasia"] == "Almacén Doña Rosa"
    assert response.data["zona"] == {"id": zona.pk, "nombre": "Zona Norte"}
    assert response.data["activo"] is True
    assert Cliente.objects.get(pk=response.data["id"]).cuit == "30-71234567-1"


@pytest.mark.parametrize(
    "campo",
    ["razon_social", "nombre_fantasia", "cuit", "direccion", "localidad", "telefono", "zona"],
)
def test_crear_cliente_exige_todos_los_campos(api_admin, body, campo):
    del body[campo]

    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 400
    assert campo in response.data


@pytest.mark.parametrize(
    ("cuit", "mensaje"),
    [
        ("30-7123456", "El CUIT debe tener 11 dígitos, con o sin guiones (XX-XXXXXXXX-X)."),
        ("30.71234567.1", "El CUIT debe tener 11 dígitos, con o sin guiones (XX-XXXXXXXX-X)."),
        ("30-71234567-2", "El CUIT no es válido: el dígito verificador no coincide."),
    ],
)
def test_crear_cliente_valida_el_cuit(api_admin, body, cuit, mensaje):
    response = api_admin.post(reverse("cliente-list"), {**body, "cuit": cuit}, format="json")

    assert response.status_code == 400
    assert response.data["cuit"] == [mensaje]


def test_crear_cliente_con_cuit_repetido_aunque_se_escriba_sin_guiones(api_admin, body):
    ClienteFactory(cuit="30-71234567-1")

    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 400
    assert response.data["cuit"] == ["Ya existe un cliente con este CUIT."]


def test_rn09_crear_cliente_en_zona_inactiva_devuelve_400(api_admin, body, zona):
    zona.desactivar()

    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 400
    assert response.data["zona"] == ["La zona Zona Norte está inactiva: elegí una zona activa."]
    assert not Cliente.objects.exists()


def test_crear_cliente_con_zona_inexistente_devuelve_400(api_admin, body):
    response = api_admin.post(reverse("cliente-list"), {**body, "zona": 999999}, format="json")

    assert response.status_code == 400
    assert response.data["zona"] == ["La zona elegida no existe."]


# --- listar ---------------------------------------------------------------------


def test_listar_clientes_paginado(api_admin):
    ClienteFactory.create_batch(21)

    response = api_admin.get(reverse("cliente-list"))

    assert response.status_code == 200
    assert response.data["count"] == 21
    assert len(response.data["results"]) == 20
    assert response.data["next"]


@pytest.mark.parametrize("search", ["rosa", "30-71234567-1", "30712345671"])
def test_listar_clientes_busca_por_nombre_o_cuit(api_admin, search):
    ClienteFactory(nombre_fantasia="Almacén Doña Rosa", cuit="30-71234567-1")
    ClienteFactory(nombre_fantasia="Kiosco Pepe", cuit="20-12345678-6")

    response = api_admin.get(reverse("cliente-list"), {"search": search})

    assert [c["nombre_fantasia"] for c in response.data["results"]] == ["Almacén Doña Rosa"]


def test_listar_clientes_filtra_por_zona_y_activo(api_admin):
    norte, sur = ZonaFactory(), ZonaFactory()
    ClienteFactory(nombre_fantasia="A norte", zona=norte)
    ClienteFactory(nombre_fantasia="B norte inactivo", zona=norte, activo=False)
    ClienteFactory(nombre_fantasia="C sur", zona=sur)

    def nombres(**params):
        response = api_admin.get(reverse("cliente-list"), params)
        return [c["nombre_fantasia"] for c in response.data["results"]]

    assert nombres(zona=norte.pk) == ["A norte", "B norte inactivo"]
    assert nombres(zona=norte.pk, activo="true") == ["A norte"]
    assert nombres(activo="false") == ["B norte inactivo"]


@pytest.mark.parametrize("params", [{"zona": "norte"}, {"activo": "quizas"}])
def test_listar_clientes_con_filtro_invalido_devuelve_400(api_admin, params):
    assert api_admin.get(reverse("cliente-list"), params).status_code == 400


# --- detalle y editar -----------------------------------------------------------


def test_detalle_de_cliente(api_admin):
    cliente = ClienteFactory(nombre_fantasia="Almacén Doña Rosa")

    response = api_admin.get(url_cliente(cliente))

    assert response.status_code == 200
    assert response.data["nombre_fantasia"] == "Almacén Doña Rosa"


def test_editar_cliente_parcial(api_admin):
    cliente = ClienteFactory(localidad="Villa María")
    otra_zona = ZonaFactory()

    response = api_admin.patch(
        url_cliente(cliente),
        {"telefono": "351 555-0000", "zona": otra_zona.pk, "cuit": "20123456786"},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["telefono"] == "351 555-0000"
    assert response.data["zona"]["id"] == otra_zona.pk
    assert response.data["cuit"] == "20-12345678-6"
    assert response.data["localidad"] == "Villa María"


def test_editar_cliente_conserva_su_propio_cuit(api_admin):
    cliente = ClienteFactory(cuit="30-71234567-1")

    response = api_admin.patch(url_cliente(cliente), {"cuit": "30712345671"}, format="json")

    assert response.status_code == 200


def test_editar_cliente_con_cuit_de_otro_devuelve_400(api_admin):
    ClienteFactory(cuit="20-12345678-6")
    cliente = ClienteFactory()

    response = api_admin.patch(url_cliente(cliente), {"cuit": "20-12345678-6"}, format="json")

    assert response.status_code == 400
    assert response.data["cuit"] == ["Ya existe un cliente con este CUIT."]


def test_rn09_editar_cliente_a_zona_inactiva_devuelve_400(api_admin):
    cliente = ClienteFactory()
    inactiva = ZonaFactory(nombre="Zona Sur", activo=False)

    response = api_admin.patch(url_cliente(cliente), {"zona": inactiva.pk}, format="json")

    assert response.status_code == 400
    assert "Zona Sur está inactiva" in response.data["zona"][0]


def test_clientes_no_tiene_delete_ni_put(api_admin, body):
    cliente = ClienteFactory()

    assert api_admin.delete(url_cliente(cliente)).status_code == 405
    assert api_admin.put(url_cliente(cliente), body, format="json").status_code == 405
    assert Cliente.objects.filter(pk=cliente.pk, activo=True).exists()


# --- activar / desactivar (RN-09) -----------------------------------------------


def test_desactivar_y_activar_cliente(api_admin):
    cliente = ClienteFactory()

    response = api_admin.post(url_cliente(cliente, "desactivar"))
    assert response.status_code == 200
    assert response.data["activo"] is False

    response = api_admin.post(url_cliente(cliente, "activar"))
    assert response.status_code == 200
    assert response.data["activo"] is True


def test_rn09_activar_cliente_de_zona_inactiva_devuelve_409(api_admin):
    zona = ZonaFactory()
    cliente = ClienteFactory(zona=zona, activo=False)
    zona.desactivar()

    response = api_admin.post(url_cliente(cliente, "activar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"


# --- permisos y visibilidad (RN-12) ---------------------------------------------


def test_operador_ve_clientes_pero_no_los_edita(body):
    cliente = ClienteFactory()
    api = cliente_api(UsuarioFactory(rol=Rol.OPERADOR))

    assert api.get(reverse("cliente-list")).status_code == 200
    assert api.get(url_cliente(cliente)).status_code == 200
    assert api.post(reverse("cliente-list"), body, format="json").status_code == 403
    assert api.patch(url_cliente(cliente), {"telefono": "1"}, format="json").status_code == 403
    assert api.post(url_cliente(cliente, "desactivar")).status_code == 403
    assert api.post(url_cliente(cliente, "activar")).status_code == 403


def test_rn12_un_cliente_ve_el_detalle_de_su_comercio():
    usuario = UsuarioFactory(rol=Rol.CLIENTE)

    response = cliente_api(usuario).get(url_cliente(usuario.cliente))

    assert response.status_code == 200
    assert response.data["id"] == usuario.cliente.pk


def test_rn12_un_cliente_ajeno_da_404():
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    ajeno = ClienteFactory()

    response = cliente_api(usuario).get(url_cliente(ajeno))

    assert response.status_code == 404


def test_rn12_un_cliente_no_lista_clientes():
    response = cliente_api(UsuarioFactory(rol=Rol.CLIENTE)).get(reverse("cliente-list"))

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("metodo", "accion"),
    [("patch", "detail"), ("post", "desactivar"), ("post", "activar")],
)
def test_un_cliente_no_modifica_ni_su_propio_comercio(metodo, accion):
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    url = url_cliente(usuario.cliente, None if accion == "detail" else accion)

    response = getattr(cliente_api(usuario), metodo)(url, {"telefono": "1"}, format="json")

    assert response.status_code == 403
    usuario.cliente.refresh_from_db()
    assert usuario.cliente.activo
    assert usuario.cliente.telefono != "1"


def test_un_cliente_no_crea_clientes(body):
    response = cliente_api(UsuarioFactory(rol=Rol.CLIENTE)).post(
        reverse("cliente-list"), body, format="json"
    )

    assert response.status_code == 403


def test_clientes_sin_autenticacion_devuelve_401():
    assert cliente_api().get(reverse("cliente-list")).status_code == 401


# --- lista de precios (HU-07) ---------------------------------------------------


def test_crear_cliente_devuelve_su_lista(api_admin, body, lista):
    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 201
    assert response.data["lista_precios"] == {"id": lista.pk, "nombre": "Minorista"}


def test_crear_cliente_exige_la_lista(api_admin, body):
    datos = {k: v for k, v in body.items() if k != "lista_precios"}

    response = api_admin.post(reverse("cliente-list"), datos, format="json")

    assert response.status_code == 400
    assert "lista_precios" in response.data
    assert not Cliente.objects.exists()


def test_crear_cliente_con_lista_inexistente_devuelve_400(api_admin, body):
    response = api_admin.post(
        reverse("cliente-list"), {**body, "lista_precios": 999999}, format="json"
    )

    assert response.status_code == 400
    assert response.data["lista_precios"] == ["La lista de precios elegida no existe."]


def test_rn09_crear_cliente_con_lista_inactiva_devuelve_400(api_admin, body, lista):
    lista.desactivar()

    response = api_admin.post(reverse("cliente-list"), body, format="json")

    assert response.status_code == 400
    assert response.data["lista_precios"] == [
        "La lista de precios Minorista está inactiva: elegí una lista activa."
    ]


def test_editar_cliente_cambia_de_lista(api_admin):
    cliente = ClienteFactory()
    otra = ListaPreciosFactory(nombre="Mayorista")

    response = api_admin.patch(url_cliente(cliente), {"lista_precios": otra.pk}, format="json")

    assert response.status_code == 200
    assert response.data["lista_precios"] == {"id": otra.pk, "nombre": "Mayorista"}


def test_rn09_editar_cliente_a_lista_inactiva_devuelve_400(api_admin):
    cliente = ClienteFactory()
    inactiva = ListaPreciosFactory(nombre="Mayorista", activo=False)

    response = api_admin.patch(url_cliente(cliente), {"lista_precios": inactiva.pk}, format="json")

    assert response.status_code == 400
    assert "Mayorista está inactiva" in response.data["lista_precios"][0]


def test_cliente_con_lista_inactiva_se_edita_conservandola(api_admin):
    lista = ListaPreciosFactory()
    cliente = ClienteFactory(lista_precios=lista, activo=False)
    lista.desactivar()

    response = api_admin.patch(
        url_cliente(cliente), {"telefono": "351 1", "lista_precios": lista.pk}, format="json"
    )

    assert response.status_code == 200


def test_rn09_activar_cliente_con_lista_inactiva_devuelve_409(api_admin):
    lista = ListaPreciosFactory(nombre="Mayorista")
    cliente = ClienteFactory(lista_precios=lista, activo=False)
    lista.desactivar()

    response = api_admin.post(url_cliente(cliente, "activar"))

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-09"
    assert "Mayorista está inactiva" in response.data["detalle"]


def test_listar_clientes_filtra_por_lista(api_admin):
    minorista = ListaPreciosFactory()
    ClienteFactory(nombre_fantasia="A", lista_precios=minorista)
    ClienteFactory(nombre_fantasia="B")

    response = api_admin.get(reverse("cliente-list"), {"lista_precios": minorista.pk})

    assert [c["nombre_fantasia"] for c in response.data["results"]] == ["A"]
    assert api_admin.get(reverse("cliente-list"), {"lista_precios": "x"}).status_code == 400
