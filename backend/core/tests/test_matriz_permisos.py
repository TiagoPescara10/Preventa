"""Matriz de permisos: cada endpoint protegido x cada rol, según la tabla de la especificación
("Roles y permisos" en docs/especificacion.md).

Para cubrir un endpoint nuevo, agregá una Fila a MATRIZ. El test de control del final falla
si una ruta de /api/v1/ no está ni en MATRIZ ni en PUBLICAS, así no se olvida ninguna.

Las requests pasan por la autenticación JWT real (Bearer access token), no por
force_authenticate, así el chequeo es el mismo que recibe el frontend.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalogo.tests.factories import (
    CategoriaFactory,
    ListaPreciosFactory,
    PrecioFactory,
    ProductoFactory,
)
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos.tests.factories import ItemPedidoFactory, PedidoFactory
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

ANONIMO = "ANONIMO"
ROLES = [Rol.ADMIN, Rol.OPERADOR, Rol.CLIENTE, ANONIMO]


def esperado(admin, operador, cliente, anonimo=401):
    return {Rol.ADMIN: admin, Rol.OPERADOR: operador, Rol.CLIENTE: cliente, ANONIMO: anonimo}


# Atajos para las filas habituales de la tabla de la especificación.
def solo_admin(ok=200):
    return esperado(ok, 403, 403)


def todos_autenticados(ok=200):
    return esperado(ok, ok, ok)


def admin_y_operador_leen(ok=200):
    return esperado(ok, ok, 403)


def admin_y_operador(ok=200):
    """Admin y Operador pueden (también escribir), el Cliente no."""
    return esperado(ok, ok, 403)


@dataclass
class Contexto:
    """Objetos a los que pueden apuntar las filas.

    Agregá campos acá a medida que aparezcan apps nuevas.
    """

    otro_usuario: object
    zona: object
    cliente_propio: object  # comercio del usuario CLIENTE que hace el request
    cliente_ajeno: object
    categoria: object
    producto: object
    lista: object  # lista de precios sin clientes asignados
    pedido_propio: object  # pedido del comercio del usuario CLIENTE (ya pasó el corte)
    pedido_ajeno: object  # pedido de otro comercio (ya pasó el corte)
    pedido_futuro_propio: object  # del comercio del CLIENTE, todavía antes del corte
    pedido_futuro_ajeno: object  # de otro comercio, todavía antes del corte


@dataclass
class Fila:
    accion: str  # texto parecido al de la tabla de la especificación, se usa como id del test
    metodo: str
    ruta: str  # nombre de la URL
    codigos: dict
    args: Callable[[Contexto], list] = lambda ctx: []
    body: Callable[[Contexto], dict] = field(default=lambda ctx: {})


def _otro(ctx):
    return [ctx.otro_usuario.pk]


def _zona(ctx):
    return [ctx.zona.pk]


def _cliente_ajeno(ctx):
    return [ctx.cliente_ajeno.pk]


def _cliente_propio(ctx):
    return [ctx.cliente_propio.pk]


def _categoria(ctx):
    return [ctx.categoria.pk]


def _producto(ctx):
    return [ctx.producto.pk]


def _lista(ctx):
    return [ctx.lista.pk]


def _pedido_propio(ctx):
    return [ctx.pedido_propio.pk]


def _pedido_ajeno(ctx):
    return [ctx.pedido_ajeno.pk]


def _pedido_futuro_propio(ctx):
    return [ctx.pedido_futuro_propio.pk]


def _pedido_futuro_ajeno(ctx):
    return [ctx.pedido_futuro_ajeno.pk]


MATRIZ = [
    # --- autenticación ---
    Fila("ver mi usuario (/me)", "get", "auth-me", todos_autenticados()),
    # --- Gestionar usuarios y roles: solo Administrador ---
    Fila("listar usuarios", "get", "usuario-list", solo_admin()),
    Fila(
        "crear usuario",
        "post",
        "usuario-list",
        solo_admin(201),
        body=lambda ctx: {
            "email": "nuevo@example.com",
            "nombre": "Nuevo",
            "rol": Rol.OPERADOR,
            "password": "Distribuidora-Cordoba-2026",
        },
    ),
    Fila("ver usuario", "get", "usuario-detail", solo_admin(), args=_otro),
    Fila(
        "editar usuario",
        "patch",
        "usuario-detail",
        solo_admin(),
        args=_otro,
        body=lambda ctx: {"nombre": "Editado"},
    ),
    Fila("desactivar usuario", "post", "usuario-desactivar", solo_admin(), args=_otro),
    Fila("activar usuario", "post", "usuario-activar", solo_admin(), args=_otro),
    # --- ABM de zonas y horarios de corte: escribe solo Administrador; Operador solo ve ---
    Fila("listar zonas", "get", "zona-list", admin_y_operador_leen()),
    Fila(
        "crear zona",
        "post",
        "zona-list",
        solo_admin(201),
        body=lambda ctx: {
            "nombre": "Zona Matriz",
            "dias_reparto": [1, 4],
            "hora_corte": "18:00",
            "monto_minimo": "150000.00",
        },
    ),
    Fila("ver zona", "get", "zona-detail", admin_y_operador_leen(), args=_zona),
    Fila(
        "editar zona",
        "patch",
        "zona-detail",
        solo_admin(),
        args=_zona,
        body=lambda ctx: {"hora_corte": "17:00"},
    ),
    Fila("desactivar zona", "post", "zona-desactivar", solo_admin(), args=_zona),
    Fila("activar zona", "post", "zona-activar", solo_admin(), args=_zona),
    # --- ABM de clientes: escribe Administrador; Operador solo ve; Cliente solo el suyo ---
    Fila("listar clientes", "get", "cliente-list", admin_y_operador_leen()),
    Fila(
        "crear cliente",
        "post",
        "cliente-list",
        solo_admin(201),
        body=lambda ctx: {
            "razon_social": "Rosa Gómez S.R.L.",
            "nombre_fantasia": "Almacén Doña Rosa",
            "cuit": "30-71234567-1",
            "direccion": "San Martín 450",
            "localidad": "Villa María",
            "telefono": "0353 452-1234",
            "zona": ctx.zona.pk,
            "lista_precios": ctx.lista.pk,
        },
    ),
    # RN-12: un Cliente ve su comercio; uno ajeno le da 404 para no revelar que existe.
    Fila("ver mi comercio", "get", "cliente-detail", todos_autenticados(), args=_cliente_propio),
    Fila(
        "ver cliente ajeno",
        "get",
        "cliente-detail",
        esperado(200, 200, 404),
        args=_cliente_ajeno,
    ),
    Fila(
        "editar cliente",
        "patch",
        "cliente-detail",
        solo_admin(),
        args=_cliente_ajeno,
        body=lambda ctx: {"telefono": "351 555-0000"},
    ),
    Fila("desactivar cliente", "post", "cliente-desactivar", solo_admin(), args=_cliente_ajeno),
    Fila("activar cliente", "post", "cliente-activar", solo_admin(), args=_cliente_ajeno),
    # --- ABM de categorías y productos: escribe Administrador; Operador solo ve ---
    # El Cliente ve los productos por el catálogo (HU-08), no por estos endpoints.
    Fila("listar categorías", "get", "categoria-list", admin_y_operador_leen()),
    Fila(
        "crear categoría",
        "post",
        "categoria-list",
        solo_admin(201),
        body=lambda ctx: {"nombre": "Categoría Matriz"},
    ),
    Fila("ver categoría", "get", "categoria-detail", admin_y_operador_leen(), args=_categoria),
    Fila(
        "editar categoría",
        "patch",
        "categoria-detail",
        solo_admin(),
        args=_categoria,
        body=lambda ctx: {"nombre": "Categoría Editada"},
    ),
    Fila("desactivar categoría", "post", "categoria-desactivar", solo_admin(), args=_categoria),
    Fila("activar categoría", "post", "categoria-activar", solo_admin(), args=_categoria),
    Fila("listar productos", "get", "producto-list", admin_y_operador_leen()),
    Fila(
        "crear producto",
        "post",
        "producto-list",
        solo_admin(201),
        body=lambda ctx: {
            "codigo": "MATRIZ-1",
            "nombre": "Galletitas de agua",
            "presentacion": "Bulto x20",
            "categoria": ctx.categoria.pk,
        },
    ),
    Fila("ver producto", "get", "producto-detail", admin_y_operador_leen(), args=_producto),
    Fila(
        "editar producto",
        "patch",
        "producto-detail",
        solo_admin(),
        args=_producto,
        body=lambda ctx: {"nombre": "Producto Editado"},
    ),
    Fila("desactivar producto", "post", "producto-desactivar", solo_admin(), args=_producto),
    Fila("activar producto", "post", "producto-activar", solo_admin(), args=_producto),
    # --- Actualizar stock: Administrador y Operador ---
    Fila(
        "actualizar stock",
        "post",
        "producto-stock",
        admin_y_operador(),
        args=_producto,
        body=lambda ctx: {"stock_disponible": 30},
    ),
    # --- ABM de listas de precios y precios: solo Administrador ---
    Fila("listar listas de precios", "get", "lista-precios-list", solo_admin()),
    Fila(
        "crear lista de precios",
        "post",
        "lista-precios-list",
        solo_admin(201),
        body=lambda ctx: {"nombre": "Lista Matriz"},
    ),
    Fila("ver lista de precios", "get", "lista-precios-detail", solo_admin(), args=_lista),
    Fila(
        "editar lista de precios",
        "patch",
        "lista-precios-detail",
        solo_admin(),
        args=_lista,
        body=lambda ctx: {"nombre": "Lista Editada"},
    ),
    Fila(
        "desactivar lista de precios",
        "post",
        "lista-precios-desactivar",
        solo_admin(),
        args=_lista,
    ),
    Fila("activar lista de precios", "post", "lista-precios-activar", solo_admin(), args=_lista),
    Fila("ver precios de una lista", "get", "lista-precios-precios", solo_admin(), args=_lista),
    Fila(
        "guardar precios de una lista",
        "patch",
        "lista-precios-precios",
        solo_admin(),
        args=_lista,
        body=lambda ctx: {"precios": [{"producto": ctx.producto.pk, "precio": "1500.00"}]},
    ),
    # --- Ver catálogo con precios: Admin y Operador cualquier lista; Cliente solo la suya ---
    # (el Cliente manda ?lista= de otra lista y se ignora: ve la de su comercio)
    Fila(
        "ver catálogo con precios",
        "get",
        "catalogo-list",
        todos_autenticados(),
        body=lambda ctx: {"lista": ctx.lista.pk},
    ),
    Fila(
        "ver categorías del catálogo",
        "get",
        "catalogo-categorias",
        todos_autenticados(),
        body=lambda ctx: {"lista": ctx.lista.pk},
    ),
    Fila("listas para elegir en el catálogo", "get", "catalogo-listas", admin_y_operador_leen()),
    Fila(
        "escribir en el catálogo (es solo lectura)",
        "post",
        "catalogo-list",
        esperado(403, 403, 403),
        body=lambda ctx: {"nombre": "x"},
    ),
    # --- Ver pedidos: Admin y Operador todos; Cliente solo los suyos (RN-12) ---
    Fila("listar pedidos", "get", "pedido-list", todos_autenticados()),
    Fila("ver pedido propio", "get", "pedido-detail", todos_autenticados(), args=_pedido_propio),
    # Un pedido de otro comercio no existe para el Cliente: 404, no 403 (RN-12).
    Fila("ver pedido ajeno", "get", "pedido-detail", esperado(200, 200, 404), args=_pedido_ajeno),
    # --- Ver panel de pedidos del día (HU-15): Admin y Operador, el Cliente no ---
    Fila("ver panel de pedidos del día", "get", "pedido-panel", admin_y_operador_leen()),
    Fila(
        "ver panel con filtros",
        "get",
        "pedido-panel",
        admin_y_operador_leen(),
        body=lambda ctx: {"fecha": "2025-01-07", "zona": ctx.zona.pk, "estado": "CONFIRMADO"},
    ),
    # --- Ver consolidado de armado (HU-16, RN-13): Admin y Operador, el Cliente no ---
    Fila("ver consolidado de armado", "get", "pedido-consolidado", admin_y_operador_leen()),
    Fila(
        "ver consolidado de una zona y fecha",
        "get",
        "pedido-consolidado",
        admin_y_operador_leen(),
        body=lambda ctx: {"fecha": "2025-01-07", "zona": ctx.zona.pk},
    ),
    # El carrito: próxima entrega, mínimo y pedido existente (HU-09 y HU-11). Admin y
    # Operador mandan ?cliente=; el Cliente siempre la ve para su comercio.
    Fila(
        "próxima entrega",
        "get",
        "pedido-proxima-entrega",
        todos_autenticados(),
        body=lambda ctx: {"cliente": ctx.cliente_propio.pk},
    ),
    # --- Crear pedido: el Cliente para su comercio (HU-09); Admin y Operador a nombre de un
    # cliente (HU-11). El Cliente no elige: un `cliente` que mande se ignora. ---
    # 4 bultos x $38.500 = $154.000, por encima del mínimo de $150.000 de la zona.
    Fila(
        "crear pedido",
        "post",
        "pedido-list",
        todos_autenticados(201),
        body=lambda ctx: {
            "cliente": ctx.cliente_propio.pk,
            "items": [{"producto": ctx.producto.pk, "cantidad": 4}],
        },
    ),
    # --- Avanzar estado (preparación, despacho, entrega): Admin y Operador (RN-10). El
    # Cliente recibe 403 también con un pedido suyo: no es que no lo vea, es que no puede. ---
    Fila(
        "avanzar estado de un pedido",
        "post",
        "pedido-estado",
        admin_y_operador(),
        args=_pedido_ajeno,
        body=lambda ctx: {"estado": "EN_PREPARACION"},
    ),
    Fila(
        "avanzar estado de un pedido propio",
        "post",
        "pedido-estado",
        admin_y_operador(),
        args=_pedido_propio,
        body=lambda ctx: {"estado": "EN_PREPARACION"},
    ),
    Fila(
        "avanzar estado de varios pedidos",
        "post",
        "pedido-estado-masivo",
        admin_y_operador(),
        body=lambda ctx: {
            "ids": [ctx.pedido_propio.pk, ctx.pedido_ajeno.pk],
            "estado": "EN_PREPARACION",
        },
    ),
    # --- Modificar o cancelar pedido antes del corte: los tres roles, el Cliente solo los
    # suyos (uno ajeno no existe para él: 404). Cancelar después del corte: solo el
    # Administrador (RN-11); el Cliente recibe 409 RN-03 (el pedido quedó bloqueado). ---
    Fila(
        "modificar pedido propio antes del corte",
        "put",
        "pedido-items",
        todos_autenticados(),
        args=_pedido_futuro_propio,
        body=lambda ctx: {"items": [{"producto": ctx.producto.pk, "cantidad": 5}]},
    ),
    Fila(
        "modificar pedido ajeno",
        "put",
        "pedido-items",
        esperado(200, 200, 404),
        args=_pedido_futuro_ajeno,
        body=lambda ctx: {"items": [{"producto": ctx.producto.pk, "cantidad": 5}]},
    ),
    Fila(
        "cancelar pedido propio antes del corte",
        "post",
        "pedido-cancelar",
        todos_autenticados(),
        args=_pedido_futuro_propio,
    ),
    Fila(
        "cancelar pedido ajeno antes del corte",
        "post",
        "pedido-cancelar",
        esperado(200, 200, 404),
        args=_pedido_futuro_ajeno,
    ),
    Fila(
        "cancelar pedido después del corte",
        "post",
        "pedido-cancelar",
        esperado(200, 403, 409),
        args=_pedido_propio,
        body=lambda ctx: {"motivo": "El comercio cerró por duelo"},
    ),
]

# Rutas que a propósito no requieren autenticación.
PUBLICAS = {"health", "health-db", "auth-login", "auth-refresh", "auth-logout"}


CASOS = [
    pytest.param(fila, rol, id=f"{fila.accion}-{rol}".replace(" ", "_"))
    for fila in MATRIZ
    for rol in ROLES
]


@pytest.mark.django_db
@pytest.mark.parametrize(("fila", "rol"), CASOS)
def test_matriz_de_permisos(fila, rol):
    ctx = Contexto(
        otro_usuario=UsuarioFactory(rol=Rol.OPERADOR),
        zona=ZonaFactory(),
        cliente_propio=ClienteFactory(),
        cliente_ajeno=ClienteFactory(),
        categoria=CategoriaFactory(),
        producto=ProductoFactory(),
        lista=ListaPreciosFactory(),
        pedido_propio=None,
        pedido_ajeno=None,
        pedido_futuro_propio=None,
        pedido_futuro_ajeno=None,
    )
    # Fecha pasada: así "crear pedido" (que usa la hora real) nunca choca con la RN-04.
    ctx.pedido_propio = PedidoFactory(cliente=ctx.cliente_propio, fecha_entrega=date(2025, 1, 7))
    ctx.pedido_ajeno = PedidoFactory(cliente=ctx.cliente_ajeno, fecha_entrega=date(2025, 1, 7))
    # Lejos en el futuro: siempre antes del corte, se modifican y cancelan libremente.
    ctx.pedido_futuro_propio = PedidoFactory(
        cliente=ctx.cliente_propio, fecha_entrega=date(2099, 1, 6)
    )
    ctx.pedido_futuro_ajeno = PedidoFactory(
        cliente=ctx.cliente_ajeno, fecha_entrega=date(2099, 1, 6)
    )
    for pedido in (ctx.pedido_futuro_propio, ctx.pedido_futuro_ajeno):
        ItemPedidoFactory(pedido=pedido, producto=ctx.producto, cantidad=4)
    # El producto tiene precio en la lista de los dos comercios: el Cliente lo puede pedir y
    # Admin y Operador pueden modificar pedidos de cualquiera de los dos.
    PrecioFactory(lista=ctx.cliente_propio.lista_precios, producto=ctx.producto)
    PrecioFactory(lista=ctx.cliente_ajeno.lista_precios, producto=ctx.producto)
    api = APIClient()
    if rol != ANONIMO:
        user = UsuarioFactory(rol=rol, cliente=ctx.cliente_propio if rol == Rol.CLIENTE else None)
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(user)}")

    url = reverse(fila.ruta, args=fila.args(ctx))
    response = getattr(api, fila.metodo)(url, fila.body(ctx), format="json")

    assert response.status_code == fila.codigos[rol], response.data


# --- controles ----------------------------------------------------------------


def _nombres_de_rutas_api(patrones=None, prefijo=""):
    """Nombres de URL de todas las rutas bajo /api/v1/."""
    patrones = get_resolver().url_patterns if patrones is None else patrones
    nombres = set()
    for p in patrones:
        ruta = prefijo + str(p.pattern)
        if isinstance(p, URLResolver):
            nombres |= _nombres_de_rutas_api(p.url_patterns, ruta)
        elif isinstance(p, URLPattern) and ruta.startswith("api/v1/") and p.name:
            nombres.add(p.name)
    return nombres


def test_toda_ruta_de_la_api_esta_en_la_matriz_o_es_publica():
    cubiertas = {f.ruta for f in MATRIZ} | PUBLICAS

    sin_cubrir = _nombres_de_rutas_api() - cubiertas

    assert not sin_cubrir, f"Agregá estas rutas a MATRIZ (o a PUBLICAS): {sorted(sin_cubrir)}"


def test_cada_fila_define_los_cuatro_roles():
    for fila in MATRIZ:
        assert set(fila.codigos) == set(ROLES), fila.accion
