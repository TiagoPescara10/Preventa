"""Documentación de la API (Swagger) completa, válida y fiel a lo que la API responde
(issue #96).

- Cada operación tiene resumen, descripción y un tag de los definidos en settings.
- `spectacular --validate --fail-on-warn` no tiene errores ni advertencias.
- Cada ejemplo respeta el esquema de su request o respuesta: no tiene campos que no
  existen y tiene los obligatorios. Así un serializer que cambia rompe el test en vez de
  dejar un ejemplo desactualizado.
- Los errores importantes (RN-06 y RN-07 con `item`, RN-04, RN-10 con `estado_actual` y
  `permitidos`, RN-09, y el 401 y el 429 del login) se reproducen contra la API real y
  coinciden con su ejemplo.
"""

import re
from datetime import datetime
from decimal import Decimal
from io import StringIO

import pytest
from django.conf import settings
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from drf_spectacular.generators import SchemaGenerator
from rest_framework.test import APIClient

from apps.clientes.tests.factories import ClienteFactory
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import EstadoPedido
from apps.pedidos.tests.factories import PedidoFactory
from apps.pedidos.tests.test_crear_pedido import armar_escenario
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

METODOS = {"get", "post", "put", "patch", "delete"}
TAGS = {tag["name"] for tag in settings.SPECTACULAR_SETTINGS["TAGS"]}


@pytest.fixture(scope="module")
def esquema():
    return SchemaGenerator().get_schema(request=None, public=True)


def _operaciones(esquema):
    for ruta, operaciones in esquema["paths"].items():
        for metodo, operacion in operaciones.items():
            if metodo in METODOS:
                yield f"{metodo.upper()} {ruta}", operacion


def _ejemplo(esquema, metodo, ruta, status, nombre):
    """El valor del ejemplo de respuesta con ese nombre (spectacular lo guarda en `summary`)."""
    contenido = esquema["paths"][ruta][metodo]["responses"][str(status)]["content"]
    ejemplos = contenido["application/json"]["examples"].values()
    return next(e["value"] for e in ejemplos if e.get("summary", "") == nombre)


# --- Completa y válida -------------------------------------------------------------------


def test_cada_operacion_tiene_resumen_descripcion_y_un_tag_conocido(esquema):
    faltan = []
    for nombre, operacion in _operaciones(esquema):
        if not operacion.get("summary", "").strip():
            faltan.append(f"{nombre}: sin resumen")
        if len(operacion.get("description", "").strip()) < 40:
            faltan.append(f"{nombre}: sin descripción (o muy corta)")
        tags = operacion.get("tags", [])
        if len(tags) != 1 or tags[0] not in TAGS:
            faltan.append(f"{nombre}: tags {tags}, se espera uno de {sorted(TAGS)}")
    assert faltan == []


def test_todas_las_secciones_tienen_endpoints(esquema):
    usados = {tag for _, operacion in _operaciones(esquema) for tag in operacion["tags"]}
    assert usados == TAGS


def test_cada_descripcion_dice_quien_puede_usarlo(esquema):
    sin_quien = [
        nombre
        for nombre, operacion in _operaciones(esquema)
        if "**Quién" not in operacion["description"]
    ]
    assert sin_quien == []


def test_los_resumenes_no_se_repiten(esquema):
    resumenes = [operacion["summary"] for _, operacion in _operaciones(esquema)]
    repetidos = {r for r in resumenes if resumenes.count(r) > 1}
    assert repetidos == set()


def test_spectacular_validate_sin_errores_ni_advertencias(tmp_path):
    salida = StringIO()
    # --fail-on-warn termina con error si hubo alguna advertencia al generar el esquema.
    call_command(
        "spectacular",
        "--validate",
        "--fail-on-warn",
        "--file",
        str(tmp_path / "schema.yml"),
        stdout=salida,
        stderr=salida,
    )
    assert "warning" not in salida.getvalue().lower(), salida.getvalue()
    assert "error" not in salida.getvalue().lower(), salida.getvalue()


def test_la_descripcion_general_explica_autenticacion_errores_y_enlaza_las_reglas(esquema):
    descripcion = esquema["info"]["description"]
    for texto in (
        "Authorization: Bearer",
        "refresh_token",
        "httpOnly",
        "/api/v1/auth/refresh/",
        '"codigo"',
        '"detalle"',
        '"item"',
        "docs/reglas-de-negocio.md",
    ):
        assert texto in descripcion


def test_authorize_usa_el_access_como_bearer(esquema):
    assert esquema["components"]["securitySchemes"]["jwtAuth"]["scheme"] == "bearer"
    protegidas = [op for _, op in _operaciones(esquema) if op.get("security")]
    assert protegidas, "ninguna operación pide el token"
    assert all({"jwtAuth": []} in op["security"] for op in protegidas)


def test_la_marca_interna_de_roles_no_queda_en_el_esquema(esquema):
    marcas = [nombre for nombre, op in _operaciones(esquema) if "x-todos-los-roles" in op]
    assert marcas == []


def test_los_endpoints_de_los_tres_roles_no_documentan_403_por_rol(esquema):
    me = esquema["paths"]["/api/v1/auth/me/"]["get"]["responses"]
    assert "403" not in me
    usuarios = esquema["paths"]["/api/v1/usuarios/"]["get"]["responses"]
    assert "403" in usuarios


def test_login_refresh_logout_y_health_no_piden_token(esquema):
    for ruta in ("/api/v1/auth/login/", "/api/v1/auth/refresh/", "/api/v1/auth/logout/"):
        assert "security" not in esquema["paths"][ruta]["post"], ruta
    assert "security" not in esquema["paths"]["/api/v1/health/"]["get"]
    assert "security" not in esquema["paths"]["/api/v1/health/db/"]["get"]


@pytest.mark.django_db
@pytest.mark.parametrize("url", ["/api/docs/", "/api/redoc/", "/api/schema/"])
def test_swagger_redoc_y_esquema_responden(url):
    assert APIClient().get(url).status_code == 200


@pytest.mark.django_db
def test_swagger_guarda_el_token_al_recargar():
    html = APIClient().get("/api/docs/").content.decode()
    assert '"persistAuthorization": true' in html


@pytest.mark.django_db
def test_redoc_usa_la_version_2():
    """Redoc 3 (el `latest` del CDN) deja la página en blanco con la plantilla de
    drf-spectacular."""
    html = APIClient().get("/api/redoc/").content.decode()
    assert "npm/redoc@2" in html


# --- Ejemplos coherentes con el esquema --------------------------------------------------


def _resolver(esquema, nodo):
    while "$ref" in nodo:
        nodo = esquema["components"]["schemas"][nodo["$ref"].rsplit("/", 1)[-1]]
    return nodo


def _problemas(esquema, nodo, valor, donde):
    """Diferencias entre un valor de ejemplo y su esquema: campos de más, obligatorios que
    faltan y objetos o listas donde no van. Con oneOf/anyOf alcanza con que coincida uno."""
    nodo = _resolver(esquema, nodo)
    if valor is None and nodo.get("nullable"):
        return []
    for clave in ("oneOf", "anyOf"):
        if clave in nodo:
            opciones = [_problemas(esquema, o, valor, donde) for o in nodo[clave]]
            return [] if any(not p for p in opciones) else min(opciones, key=len)
    if "allOf" in nodo:
        return [p for parte in nodo["allOf"] for p in _problemas(esquema, parte, valor, donde)]
    if valor is None:
        return [] if nodo.get("nullable") or nodo.get("type") is None else [f"{donde}: null"]
    if nodo.get("type") == "array":
        if not isinstance(valor, list):
            return [f"{donde}: se espera una lista"]
        return [
            p
            for i, item in enumerate(valor)
            for p in _problemas(esquema, nodo.get("items", {}), item, f"{donde}[{i}]")
        ]
    if "properties" in nodo:
        if not isinstance(valor, dict):
            return [f"{donde}: se espera un objeto"]
        propiedades = nodo["properties"]
        problemas = [f"{donde}.{c}: no existe" for c in valor if c not in propiedades]
        problemas += [f"{donde}.{c}: falta" for c in nodo.get("required", []) if c not in valor]
        for clave, sub in valor.items():
            if clave in propiedades:
                problemas += _problemas(esquema, propiedades[clave], sub, f"{donde}.{clave}")
        return problemas
    if nodo.get("type") == "object" and not isinstance(valor, dict):
        return [f"{donde}: se espera un objeto"]
    return []


def _ejemplos(esquema, *, requests=True):
    """(nombre, esquema, valor) de cada ejemplo de request y de respuesta."""
    for nombre, operacion in _operaciones(esquema):
        cuerpo = operacion.get("requestBody", {}).get("content", {}).get("application/json", {})
        for ejemplo in cuerpo.get("examples", {}).values() if requests else ():
            titulo = ejemplo.get("summary", "")
            yield f"{nombre} · request «{titulo}»", cuerpo["schema"], ejemplo["value"]
        for status, respuesta in operacion["responses"].items():
            contenido = respuesta.get("content", {}).get("application/json", {})
            for ejemplo in contenido.get("examples", {}).values():
                titulo = ejemplo.get("summary", "")
                yield f"{nombre} · {status} «{titulo}»", contenido["schema"], ejemplo["value"]


def test_cada_ejemplo_coincide_con_su_esquema(esquema):
    problemas = [
        f"{nombre}: {p}"
        for nombre, nodo, valor in _ejemplos(esquema)
        for p in _problemas(esquema, nodo, valor, "")
    ]
    assert problemas == []


def test_cada_operacion_tiene_ejemplos(esquema):
    sin_ejemplo = []
    for nombre, operacion in _operaciones(esquema):
        exito = [s for s in operacion["responses"] if s.startswith("2")]
        if exito == ["204"]:
            continue  # logout: sin body
        contenido = operacion["responses"][exito[0]].get("content", {}).get("application/json")
        if not contenido or not contenido.get("examples"):
            sin_ejemplo.append(nombre)
    assert sin_ejemplo == []


def test_cada_error_documentado_tiene_un_ejemplo(esquema):
    sin_ejemplo = []
    for nombre, operacion in _operaciones(esquema):
        for status, respuesta in operacion["responses"].items():
            if status.startswith("4"):
                contenido = respuesta.get("content", {}).get("application/json", {})
                if not contenido.get("examples"):
                    sin_ejemplo.append(f"{nombre} {status}")
    assert sin_ejemplo == []


def test_los_errores_de_reglas_usan_un_codigo_rn_valido(esquema):
    for nombre, _, valor in _ejemplos(esquema, requests=False):
        if isinstance(valor, dict) and "codigo" in valor and "detalle" in valor:
            assert re.fullmatch(r"RN-(0[1-9]|1[0-5])", valor["codigo"]), nombre


# --- Ejemplos de error = respuestas reales -----------------------------------------------

LUNES_10 = datetime(2026, 12, 7, 10, 0, tzinfo=ZONA_HORARIA)


@pytest.fixture
def e(db, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: LUNES_10)
    return armar_escenario()


def _api(usuario):
    cliente = APIClient()
    cliente.force_authenticate(usuario)
    return cliente


def _misma_forma(real, ejemplo):
    """Mismos campos, mismo código de regla y, si están, mismos estados de RN-10."""
    assert set(real) == set(ejemplo), (real, ejemplo)
    for campo in ("codigo", "estado_actual", "permitidos"):
        if campo in ejemplo:
            assert real[campo] == ejemplo[campo], (real, ejemplo)


PEDIDOS = "/api/v1/pedidos/"
PEDIDO = "/api/v1/pedidos/{id}/"


@pytest.mark.parametrize(
    ("nombre", "items"),
    [
        ("RN-06: sin stock suficiente", lambda e: [{"producto": e.aceite.pk, "cantidad": 9}]),
        ("RN-07: cantidad fuera de rango", lambda e: [{"producto": e.yerba.pk, "cantidad": 1000}]),
        (
            "RN-07: producto repetido",
            lambda e: [
                {"producto": e.yerba.pk, "cantidad": 2},
                {"producto": e.yerba.pk, "cantidad": 3},
            ],
        ),
        ("RN-07: sin productos", lambda e: []),
        ("RN-01: no llega al mínimo", lambda e: [{"producto": e.yerba.pk, "cantidad": 1}]),
    ],
)
def test_errores_400_de_los_items_como_en_el_ejemplo(esquema, e, nombre, items):
    respuesta = _api(e.usuario).post(PEDIDOS, {"items": items(e)}, format="json")

    assert respuesta.status_code == 400
    ejemplo = _ejemplo(esquema, "post", PEDIDOS, 400, nombre)
    _misma_forma(respuesta.json(), ejemplo)
    if "item" in ejemplo:
        assert respuesta.json()["item"] == items(e)[0]["producto"]


def test_rn04_como_en_el_ejemplo(esquema, e):
    items = [{"producto": e.yerba.pk, "cantidad": 4}]
    _api(e.usuario).post(PEDIDOS, {"items": items}, format="json")

    respuesta = _api(e.usuario).post(PEDIDOS, {"items": items}, format="json")

    assert respuesta.status_code == 409
    _misma_forma(
        respuesta.json(),
        _ejemplo(esquema, "post", PEDIDOS, 409, "RN-04: ya hay un pedido para esa fecha"),
    )
    assert "A-1001" in respuesta.json()["detalle"]


def test_rn09_comercio_inactivo_como_en_el_ejemplo(esquema, e):
    inactivo = ClienteFactory(zona=e.zona, lista_precios=e.lista, activo=False)
    operador = UsuarioFactory(rol=Rol.OPERADOR)
    body = {"cliente": inactivo.pk, "items": [{"producto": e.yerba.pk, "cantidad": 4}]}

    respuesta = _api(operador).post(PEDIDOS, body, format="json")

    assert respuesta.status_code == 403
    _misma_forma(
        respuesta.json(), _ejemplo(esquema, "post", PEDIDOS, 403, "RN-09: comercio inactivo")
    )


def test_rn10_transicion_como_en_el_ejemplo(esquema, e):
    pedido = PedidoFactory(cliente=e.cliente, estado=EstadoPedido.EN_PREPARACION)
    operador = UsuarioFactory(rol=Rol.OPERADOR)
    ruta = PEDIDO + "estado/"

    respuesta = _api(operador).post(
        ruta.format(id=pedido.pk), {"estado": "ENTREGADO"}, format="json"
    )

    assert respuesta.status_code == 409
    _misma_forma(
        respuesta.json(),
        _ejemplo(esquema, "post", ruta, 409, "RN-10: transición no permitida"),
    )


def test_rn10_cambio_masivo_como_en_el_ejemplo(esquema, e):
    confirmado = PedidoFactory(cliente=e.cliente)
    entregado = PedidoFactory(estado=EstadoPedido.ENTREGADO)
    operador = UsuarioFactory(rol=Rol.OPERADOR)
    ruta = PEDIDOS + "estado-masivo/"

    respuesta = _api(operador).post(
        ruta, {"ids": [confirmado.pk, entregado.pk], "estado": "EN_PREPARACION"}, format="json"
    )

    assert respuesta.status_code == 409
    ejemplo = _ejemplo(esquema, "post", ruta, 409, "RN-10: alguno no puede")
    _misma_forma(respuesta.json(), ejemplo)
    assert respuesta.json()["pedidos"] == [
        ejemplo["pedidos"][0] | {"id": entregado.pk, "numero": entregado.numero}
    ]


def test_rn11_cancelar_sin_motivo_como_en_el_ejemplo(esquema, e):
    pedido = PedidoFactory(cliente=e.cliente, estado=EstadoPedido.EN_PREPARACION, total=Decimal(1))
    admin = UsuarioFactory(rol=Rol.ADMIN)
    ruta = PEDIDO + "cancelar/"

    respuesta = _api(admin).post(ruta.format(id=pedido.pk), {"motivo": ""}, format="json")

    assert respuesta.status_code == 400
    assert respuesta.json() == _ejemplo(esquema, "post", ruta, 400, "RN-11: falta el motivo")


LOGIN = "/api/v1/auth/login/"


@pytest.mark.django_db
def test_login_401_como_en_el_ejemplo(esquema):
    usuario = UsuarioFactory(rol=Rol.OPERADOR)

    respuesta = APIClient().post(
        LOGIN, {"email": usuario.email, "password": "incorrecta"}, format="json"
    )

    assert respuesta.status_code == 401
    assert respuesta.json() == _ejemplo(esquema, "post", LOGIN, 401, "Credenciales incorrectas")


@pytest.mark.django_db
def test_login_429_como_en_el_ejemplo(esquema):
    cliente = APIClient()
    body = {"email": "nadie@example.com", "password": "incorrecta"}
    for _ in range(10):  # 10 por hora por email
        cliente.post(LOGIN, body, format="json")

    respuesta = cliente.post(LOGIN, body, format="json")

    assert respuesta.status_code == 429
    assert respuesta.json() == _ejemplo(esquema, "post", LOGIN, 429, "Demasiados intentos")
    assert respuesta["Retry-After"]


@pytest.mark.django_db
def test_401_sin_token_como_en_el_ejemplo_comun(esquema):
    respuesta = APIClient().get(PEDIDOS)

    assert respuesta.status_code == 401
    assert respuesta.json() == _ejemplo(esquema, "get", PEDIDOS, 401, "Sin token")


@pytest.mark.django_db
def test_403_sin_permiso_como_en_el_ejemplo_comun(esquema):
    cliente = UsuarioFactory(rol=Rol.CLIENTE)
    ruta = "/api/v1/usuarios/"

    respuesta = _api(cliente).get(ruta)

    assert respuesta.status_code == 403
    assert respuesta.json() == _ejemplo(esquema, "get", ruta, 403, "Sin permiso")


@pytest.mark.django_db
def test_404_como_en_el_ejemplo_comun(esquema):
    admin = UsuarioFactory(rol=Rol.ADMIN)

    respuesta = _api(admin).get(reverse("pedido-detail", args=[999_999]))

    assert respuesta.status_code == 404
    assert respuesta.json() == _ejemplo(esquema, "get", PEDIDO, 404, "No existe")
