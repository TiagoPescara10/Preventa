"""Piezas compartidas de la documentación de la API (OpenAPI con drf-spectacular).

- Los formatos de error, como componentes del esquema: `ErrorRegla` ({codigo, detalle,
  item, …}), `ErrorValidacion` ({campo: [mensajes]}) y `ErrorDetalle` ({detail}).
- `errores()` y los helpers de ejemplos, para que cada app declare los errores propios de
  sus endpoints con ejemplos reales.
- `agregar_errores_comunes`, un hook que agrega a cada operación los errores que comparten
  todas (401 sin token, 403 sin permiso, 404 de un id inexistente), así no se repiten en
  cada endpoint.

Los textos de los ejemplos son los que devuelve la API de verdad: se tomaron corriendo los
endpoints con los datos demo, y core/tests/test_esquema_api.py verifica que sigan
coincidiendo con las respuestas reales.
"""

from drf_spectacular.extensions import OpenApiSerializerExtension
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, PolymorphicProxySerializer
from rest_framework import serializers

# --- Tags (secciones de Swagger) --------------------------------------------------------

TAG_AUTENTICACION = "Autenticación"
TAG_USUARIOS = "Usuarios"
TAG_ZONAS = "Zonas"
TAG_CLIENTES = "Clientes"
TAG_CATALOGO = "Catálogo"
TAG_LISTAS = "Listas de precios"
TAG_PEDIDOS = "Pedidos"
TAG_PANEL = "Panel"
TAG_SISTEMA = "Sistema"

# Las descripciones y el orden de los tags están en SPECTACULAR_SETTINGS["TAGS"].


# --- Formatos de error -------------------------------------------------------------------


class PedidoRechazadoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    numero = serializers.CharField()
    estado_actual = serializers.CharField()
    permitidos = serializers.ListField(child=serializers.CharField())


class ErrorReglaSerializer(serializers.Serializer):
    """Una regla de negocio rechazó la operación (ver docs/reglas-de-negocio.md)."""

    codigo = serializers.CharField(help_text="Código de la regla: de RN-01 a RN-15.")
    detalle = serializers.CharField(help_text="Mensaje para mostrarle al usuario, en castellano.")
    item = serializers.IntegerField(
        required=False,
        help_text="Si el problema es de un ítem del pedido: el id del producto de ese ítem.",
    )
    estado_actual = serializers.CharField(
        required=False, help_text="RN-10: el estado en el que está el pedido."
    )
    permitidos = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="RN-10: los estados a los que puede pasar desde el actual.",
    )
    pedidos = PedidoRechazadoSerializer(
        many=True,
        required=False,
        help_text="RN-10 en el cambio masivo: todos los pedidos que no pueden cambiar.",
    )


class ErrorDetalleSerializer(serializers.Serializer):
    """Error de autenticación, de permisos, de recurso inexistente o de límite de intentos."""

    detail = serializers.CharField()
    code = serializers.CharField(
        required=False, help_text="Con un token inválido o vencido: `token_not_valid`."
    )
    messages = serializers.ListField(
        child=serializers.DictField(), required=False, help_text="Detalle del token rechazado."
    )


class ErrorValidacionSerializer(serializers.Serializer):
    """Datos inválidos: un objeto con la lista de mensajes de cada campo con error.

    Su esquema (un objeto con claves libres) lo arma la extensión de abajo: un serializer
    de DRF no puede describir claves que dependen del endpoint.
    """


class _ErrorValidacionExtension(OpenApiSerializerExtension):
    target_class = ErrorValidacionSerializer

    def map_serializer(self, auto_schema, direction):
        return {
            "type": "object",
            "description": (
                "Datos inválidos: cada clave es un campo con error y su valor, la lista de "
                "mensajes. En listas anidadas, el índice del elemento con error."
            ),
            "additionalProperties": {
                "oneOf": [
                    {"type": "array", "items": {"type": "string"}},
                    {"type": "object"},
                ]
            },
        }


Error400 = PolymorphicProxySerializer(
    component_name="Error400",
    serializers=[ErrorValidacionSerializer, ErrorReglaSerializer],
    resource_type_field_name=None,
)
Error403 = PolymorphicProxySerializer(
    component_name="Error403",
    serializers=[ErrorDetalleSerializer, ErrorReglaSerializer],
    resource_type_field_name=None,
)

_RESPUESTAS = {
    400: (
        Error400,
        "Datos inválidos ({campo: [mensajes]}) o una regla de negocio rechazó la operación "
        "({codigo, detalle, item}).",
    ),
    401: (ErrorDetalleSerializer, "Falta el access token, o es inválido o venció."),
    403: (
        Error403,
        "El rol no tiene permiso ({detail}) o una regla de negocio impide la acción "
        "({codigo, detalle}).",
    ),
    404: (ErrorDetalleSerializer, "No existe, o no es visible para este usuario (RN-12)."),
    409: (ErrorReglaSerializer, "Conflicto con el estado actual ({codigo, detalle, …})."),
    429: (ErrorDetalleSerializer, "Demasiados intentos: esperar el tiempo que indica."),
}


def errores(*codigos: int) -> dict:
    """Las respuestas de error de una operación, para `extend_schema(responses=...)`.

    Los ejemplos van en `examples` de la operación, con `error(...)`.
    """
    return {
        codigo: OpenApiResponse(response=_RESPUESTAS[codigo][0], description=_RESPUESTAS[codigo][1])
        for codigo in codigos
    }


# --- Ejemplos ----------------------------------------------------------------------------


def pedido(nombre: str, valor, descripcion: str = "") -> OpenApiExample:
    """Ejemplo del body del request."""
    return OpenApiExample(nombre, value=valor, description=descripcion, request_only=True)


def respuesta(nombre: str, valor, status: int = 200, descripcion: str = "") -> OpenApiExample:
    """Ejemplo de una respuesta exitosa."""
    return OpenApiExample(
        nombre,
        value=valor,
        description=descripcion,
        response_only=True,
        status_codes=[str(status)],
    )


def error(status: int, nombre: str, valor, descripcion: str = "") -> OpenApiExample:
    """Ejemplo de una respuesta de error."""
    return respuesta(nombre, valor, status=status, descripcion=descripcion)


# Errores comunes a muchas operaciones (los agrega el hook).
SIN_TOKEN = {"detail": "Las credenciales de autenticación no se proveyeron."}
TOKEN_INVALIDO = {
    "detail": "El token proporcionado no es válido para ningún tipo.",
    "code": "token_not_valid",
    "messages": [
        {"token_class": "AccessToken", "token_type": "access", "message": "Token is invalid"}
    ],
}
SIN_PERMISO = {"detail": "Usted no tiene permiso para realizar esta acción."}
NO_ENCONTRADO = {"detail": "No Pedido matches the given query."}

# Errores de validación con el formato de DRF.
CAMPO_REQUERIDO = "Este campo es requerido."


# --- Hook: errores comunes ---------------------------------------------------------------

_COMPONENTES = {
    "ErrorDetalle": {
        "type": "object",
        "description": ErrorDetalleSerializer.__doc__.strip(),
        "properties": {
            "detail": {"type": "string"},
            "code": {
                "type": "string",
                "description": "Con un token inválido o vencido: `token_not_valid`.",
            },
            "messages": {
                "type": "array",
                "items": {"type": "object"},
                "description": "Detalle del token rechazado.",
            },
        },
        "required": ["detail"],
    },
}
_EJEMPLOS_COMUNES = {
    "401": {
        "Sin token": {
            "value": SIN_TOKEN,
            "summary": "Sin token",
            "description": "No se mandó el header `Authorization: Bearer <access>`.",
        },
        "Token inválido o vencido": {
            "value": TOKEN_INVALIDO,
            "summary": "Token inválido o vencido",
            "description": (
                "El access venció (dura 15 minutos) o no es válido: pedir uno nuevo con "
                "`POST /api/v1/auth/refresh/`."
            ),
        },
    },
    "403": {
        "Sin permiso": {
            "value": SIN_PERMISO,
            "summary": "Sin permiso",
            "description": "El rol del usuario no puede usar este endpoint.",
        },
    },
    "404": {
        "No existe": {
            "value": NO_ENCONTRADO,
            "summary": "No existe",
            "description": (
                "El id no existe o, para un CLIENTE, es de otro comercio (RN-12). El texto "
                "nombra el modelo (Pedido, Cliente, Zona…)."
            ),
        },
    },
}
# Marca para las operaciones que pueden usar los tres roles: no responden 403 por rol.
# Se declara en la operación (`extend_schema(extensions=TODOS_LOS_ROLES)`) y el hook la
# saca del esquema publicado.
_MARCA_TODOS_LOS_ROLES = "x-todos-los-roles"
TODOS_LOS_ROLES = {_MARCA_TODOS_LOS_ROLES: True}


def _agregar(operacion: dict, status: str, descripcion: str, schema_ref: str) -> None:
    respuestas = operacion.setdefault("responses", {})
    if status not in respuestas:
        respuestas[status] = {
            "description": descripcion,
            "content": {"application/json": {"schema": {"$ref": schema_ref}}},
        }
    contenido = respuestas[status].setdefault("content", {}).setdefault("application/json", {})
    ejemplos = contenido.setdefault("examples", {})
    for nombre, ejemplo in _EJEMPLOS_COMUNES[status].items():
        ejemplos.setdefault(nombre, ejemplo)


def agregar_errores_comunes(result, generator, request, public):
    """POSTPROCESSING_HOOK de drf-spectacular.

    A cada operación autenticada le agrega el 401 (sin token o token inválido) y, salvo
    las marcadas con TODOS_LOS_ROLES, el 403 por rol; a cada ruta con `{id}`, el 404. Si
    la operación ya declara ese status (con sus ejemplos propios), solo le suma el ejemplo
    común.
    """
    componentes = result.setdefault("components", {}).setdefault("schemas", {})
    for nombre, esquema in _COMPONENTES.items():
        componentes.setdefault(nombre, esquema)

    for ruta, operaciones in result.get("paths", {}).items():
        for operacion in operaciones.values():
            autenticada = bool(operacion.get("security"))
            todos_los_roles = operacion.pop(_MARCA_TODOS_LOS_ROLES, False)
            if autenticada:
                _agregar(operacion, "401", _RESPUESTAS[401][1], "#/components/schemas/ErrorDetalle")
                if not todos_los_roles:
                    ref = (
                        "#/components/schemas/Error403"
                        if "Error403" in componentes
                        else "#/components/schemas/ErrorDetalle"
                    )
                    _agregar(operacion, "403", _RESPUESTAS[403][1], ref)
            if "{id}" in ruta:
                _agregar(operacion, "404", _RESPUESTAS[404][1], "#/components/schemas/ErrorDetalle")

    esquemas = result["components"].get("securitySchemes", {})
    if "jwtAuth" in esquemas:
        esquemas["jwtAuth"]["description"] = (
            "Pegá el `access` que devuelve `POST /api/v1/auth/login/` (sin la palabra "
            "Bearer). Dura 15 minutos; después, pedí otro con `POST /api/v1/auth/refresh/`."
        )
    return result
