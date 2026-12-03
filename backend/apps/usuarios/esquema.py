"""Documentación OpenAPI de autenticación y usuarios (ver core/esquema.py).

Los ejemplos son respuestas reales de la API con los datos demo (seed_demo).
"""

from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers

from core.esquema import (
    CAMPO_REQUERIDO,
    TAG_AUTENTICACION,
    TAG_USUARIOS,
    TODOS_LOS_ROLES,
    error,
    errores,
    pedido,
    respuesta,
)

from .serializers import (
    UsuarioAdminSerializer,
    UsuarioCrearSerializer,
    UsuarioEditarSerializer,
    UsuarioFiltroSerializer,
    UsuarioSerializer,
)

# --- Datos de ejemplo --------------------------------------------------------------------

ACCESS = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzk2…"

USUARIO_OPERADOR = {
    "id": 50,
    "email": "operador@preventa-demo.example",
    "nombre": "Diego Paz",
    "rol": "OPERADOR",
    "comercio": None,
}
USUARIO_CLIENTE = {
    "id": 51,
    "email": "cliente.centro@preventa-demo.example",
    "nombre": "Aurelio Ferreyra",
    "rol": "CLIENTE",
    "comercio": {
        "id": 57,
        "nombre_fantasia": "Almacén Don Aurelio",
        "zona": {"id": 19, "nombre": "Zona Centro"},
    },
}
USUARIO_NUEVO = {
    "id": 57,
    "email": "lucia.gomez@example.com",
    "nombre": "Lucía Gómez",
    "rol": "OPERADOR",
    "cliente": None,
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.314875-03:00",
    "actualizado_en": "2026-12-03T10:31:16.314880-03:00",
}
USUARIO_CLIENTE_ADMIN = {
    "id": 51,
    "email": "cliente.centro@preventa-demo.example",
    "nombre": "Aurelio Ferreyra",
    "rol": "CLIENTE",
    "cliente": {
        "id": 57,
        "nombre_fantasia": "Almacén Don Aurelio",
        "zona": {"id": 19, "nombre": "Zona Centro"},
    },
    "activo": True,
    "creado_en": "2026-12-03T10:11:43.979348-03:00",
    "actualizado_en": "2026-12-03T10:11:43.979353-03:00",
}

# --- Autenticación -----------------------------------------------------------------------

_LoginEntrada = inline_serializer(
    "LoginEntrada",
    {
        "email": serializers.EmailField(),
        "password": serializers.CharField(style={"input_type": "password"}),
    },
)
_LoginRespuesta = inline_serializer(
    "LoginRespuesta",
    {
        "access": serializers.CharField(help_text="Access token (JWT), dura 15 minutos."),
        "usuario": UsuarioSerializer(),
    },
)
_AccessToken = inline_serializer("AccessToken", {"access": serializers.CharField()})

_ORIGEN = (
    "Rechaza con 403 un pedido de otro sitio: si viene el header `Origin`, tiene que ser el "
    "de la API o el del frontend (defensa contra CSRF, ver docs/seguridad.md)."
)
_ORIGEN_NO_PERMITIDO = error(
    403,
    "Origen no permitido",
    {"detail": "Origen no permitido: este pedido tiene que venir desde la aplicación."},
    "El header `Origin` es de otro sitio.",
)

LOGIN = extend_schema(
    tags=[TAG_AUTENTICACION],
    summary="Iniciar sesión",
    description=(
        "Valida email y contraseña. Devuelve el **access token** (15 minutos) y los datos "
        "del usuario, y deja el **refresh token** en la cookie `httpOnly` `refresh_token` "
        "(7 días, path `/api/v1/auth/`).\n\n"
        "Para usar el resto de la API, pegar el `access` en **Authorize** (arriba a la "
        "derecha).\n\n"
        "**Quién:** cualquiera (no requiere token). Un usuario desactivado no puede entrar "
        "(RN-09) y recibe el mismo 401 que una contraseña incorrecta, para no revelar qué "
        "emails existen.\n\n"
        "**Límite de intentos:** 20 por minuto por IP y 10 por hora por email. Al pasarlo, "
        "429 con el header `Retry-After`.\n\n" + _ORIGEN
    ),
    request=_LoginEntrada,
    responses={
        200: OpenApiResponse(
            _LoginRespuesta,
            description="Sesión iniciada. La respuesta trae `Set-Cookie: refresh_token=…`.",
        ),
        **errores(400, 401, 403, 429),
    },
    auth=[],
    examples=[
        pedido("Login", {"email": "operador@preventa-demo.example", "password": "••••••••"}),
        respuesta("Sesión iniciada", {"access": ACCESS, "usuario": USUARIO_OPERADOR}),
        error(400, "Falta la contraseña", {"password": [CAMPO_REQUERIDO]}),
        error(
            401,
            "Credenciales incorrectas",
            {"detail": "No se encontró una cuenta activa con las credenciales proporcionadas."},
            "Email inexistente, contraseña incorrecta o usuario desactivado: el mismo mensaje.",
        ),
        _ORIGEN_NO_PERMITIDO,
        error(
            429,
            "Demasiados intentos",
            {"detail": "Demasiados intentos de inicio de sesión. Probá de nuevo en 60 minutos."},
            "Se pasó el límite por email (10 por hora). La espera también va en `Retry-After`.",
        ),
    ],
)

REFRESH = extend_schema(
    tags=[TAG_AUTENTICACION],
    summary="Renovar el access token",
    description=(
        "Con la cookie `refresh_token`, que el navegador manda sola, devuelve un access "
        "nuevo. Se usa cuando una llamada responde 401 porque el access venció. No lleva "
        "body.\n\n"
        "**Quién:** cualquiera con la cookie. Un refresh invalidado por logout, vencido o de "
        "un usuario desactivado da 401.\n\n" + _ORIGEN
    ),
    request=None,
    responses={200: _AccessToken, **errores(401, 403)},
    auth=[],
    examples=[
        respuesta("Access nuevo", {"access": ACCESS}),
        error(401, "Sin cookie", {"detail": "Falta el refresh token."}),
        error(
            401,
            "Refresh inválido o vencido",
            {"detail": "Refresh token inválido o expirado."},
            "Venció, se cerró la sesión con logout o el usuario fue desactivado.",
        ),
        _ORIGEN_NO_PERMITIDO,
    ],
)

LOGOUT = extend_schema(
    tags=[TAG_AUTENTICACION],
    summary="Cerrar sesión",
    description=(
        "Invalida el refresh de la cookie (blacklist), así una copia del token deja de "
        "servir, y borra la cookie. Responde 204 aunque no haya cookie o ya no sea válida.\n\n"
        "**Quién:** cualquiera.\n\n" + _ORIGEN
    ),
    request=None,
    responses={204: OpenApiResponse(description="Sesión cerrada."), **errores(403)},
    auth=[],
    examples=[_ORIGEN_NO_PERMITIDO],
)

ME = extend_schema(
    tags=[TAG_AUTENTICACION],
    summary="Usuario actual",
    description=(
        "Los datos del usuario del access token. Para un CLIENTE incluye su `comercio` (id, "
        "nombre y zona); para ADMIN y OPERADOR, `comercio` es null.\n\n"
        "**Quién:** los tres roles."
    ),
    responses=UsuarioSerializer,
    extensions=TODOS_LOS_ROLES,
    examples=[
        respuesta("Cliente", USUARIO_CLIENTE),
        respuesta("Operador", USUARIO_OPERADOR),
    ],
)

# --- Usuarios ----------------------------------------------------------------------------

_SOLO_ADMIN = "**Quién:** solo ADMIN."
_RN15_DESACTIVAR = error(
    409,
    "RN-15: desactivarse a sí mismo",
    {"codigo": "RN-15", "detalle": "No podés desactivar tu propio usuario."},
)
_RN15_ROL = error(
    409,
    "RN-15: quitarse el rol de administrador",
    {"codigo": "RN-15", "detalle": "No podés quitarte el rol de Administrador."},
)

USUARIOS = {
    "list": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Listar usuarios",
        description=(
            "Usuarios de los tres roles, activos e inactivos, paginados. Filtros: `search` "
            "(email o nombre), `rol` y `activo`.\n\n" + _SOLO_ADMIN
        ),
        parameters=[UsuarioFiltroSerializer],
        examples=[respuesta("Operador", USUARIO_NUEVO)],
    ),
    "create": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Crear un usuario",
        description=(
            "Crea un usuario activo con la contraseña indicada, que tiene que cumplir los "
            "validadores de Django (largo mínimo, no común, no solo números, distinta del "
            "email y del nombre). El email no distingue mayúsculas y no se puede repetir.\n\n"
            "Un CLIENTE tiene que estar vinculado a un comercio activo (`cliente`, RN-09). "
            "Para ADMIN y OPERADOR, `cliente` va null.\n\n" + _SOLO_ADMIN
        ),
        request=UsuarioCrearSerializer,
        responses={201: UsuarioAdminSerializer, **errores(400)},
        examples=[
            pedido(
                "Operador",
                {
                    "email": "lucia.gomez@example.com",
                    "nombre": "Lucía Gómez",
                    "rol": "OPERADOR",
                    "password": "Reparto-2026!",
                },
            ),
            pedido(
                "Cliente",
                {
                    "email": "compras@almacenlosgomez.com.ar",
                    "nombre": "Raúl Gómez",
                    "rol": "CLIENTE",
                    "cliente": 69,
                    "password": "Reparto-2026!",
                },
            ),
            respuesta("Creado", USUARIO_NUEVO, status=201),
            error(400, "Email repetido", {"email": ["Ya existe un usuario con este email."]}),
            error(
                400,
                "Contraseña débil",
                {
                    "password": [
                        "La contraseña es demasiado corta. Debe contener por lo menos 8 "
                        "caracteres.",
                        "La contraseña tiene un valor demasiado común.",
                        "La contraseña está formada completamente por dígitos.",
                    ]
                },
            ),
            error(
                400,
                "Cliente sin comercio",
                {"cliente": ["Un usuario de rol Cliente tiene que estar vinculado a un comercio."]},
            ),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Ver un usuario",
        description="Detalle de un usuario, activo o inactivo.\n\n" + _SOLO_ADMIN,
        examples=[respuesta("Cliente", USUARIO_CLIENTE_ADMIN)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Editar nombre, rol o comercio",
        description=(
            "Cambia `nombre`, `rol` y/o `cliente`. El email y la contraseña no se editan "
            "acá: se ignoran. Si deja de ser CLIENTE, se desvincula del comercio solo.\n\n"
            "**RN-15:** un administrador no puede quitarse a sí mismo el rol ADMIN (409); sí "
            "a otro administrador.\n\n" + _SOLO_ADMIN
        ),
        request=UsuarioEditarSerializer,
        responses={200: UsuarioAdminSerializer, **errores(400, 409)},
        examples=[
            pedido("Cambiar el nombre", {"nombre": "Lucía B. Gómez"}),
            pedido("Pasar a cliente", {"rol": "CLIENTE", "cliente": 69}),
            respuesta("Editado", USUARIO_NUEVO | {"nombre": "Lucía B. Gómez"}),
            _RN15_ROL,
            error(
                400,
                "Comercio en otro rol",
                {"cliente": ["Solo los usuarios de rol Cliente se vinculan a un comercio."]},
            ),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Desactivar un usuario",
        description=(
            "Baja lógica (RN-09): el usuario no puede iniciar sesión ni renovar su token, "
            "pero sus pedidos y su historial quedan.\n\n"
            "**RN-15:** un administrador no puede desactivarse a sí mismo (409).\n\n" + _SOLO_ADMIN
        ),
        request=None,
        responses={200: UsuarioAdminSerializer, **errores(409)},
        examples=[respuesta("Desactivado", USUARIO_NUEVO | {"activo": False}), _RN15_DESACTIVAR],
    ),
    "activar": extend_schema(
        tags=[TAG_USUARIOS],
        summary="Activar un usuario",
        description=(
            "Vuelve a habilitar a un usuario desactivado: puede iniciar sesión otra vez. Si "
            "ya estaba activo, no cambia nada.\n\n" + _SOLO_ADMIN
        ),
        request=None,
        responses=UsuarioAdminSerializer,
        examples=[respuesta("Activado", USUARIO_NUEVO)],
    ),
}
