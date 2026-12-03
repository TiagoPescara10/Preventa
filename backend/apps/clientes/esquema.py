"""Documentación OpenAPI de zonas y clientes (ver core/esquema.py).

Los ejemplos son respuestas reales de la API con los datos demo (seed_demo).
"""

from drf_spectacular.utils import extend_schema

from core.esquema import TAG_CLIENTES, TAG_ZONAS, error, errores, pedido, respuesta

from .serializers import (
    ClienteEscrituraSerializer,
    ClienteFiltroSerializer,
    ClienteSerializer,
    ZonaEscrituraSerializer,
    ZonaFiltroSerializer,
    ZonaSerializer,
)

# --- Zonas -------------------------------------------------------------------------------

ZONA_NORTE = {
    "id": 20,
    "nombre": "Zona Norte",
    "dias_reparto": [0, 2, 4],
    "hora_corte": "16:00:00",
    "monto_minimo": "120000.00",
    "activo": True,
    "creado_en": "2026-12-03T10:11:42.124506-03:00",
    "actualizado_en": "2026-12-03T10:11:42.124518-03:00",
}
ZONA_NUEVA = {
    "id": 24,
    "nombre": "Zona Oeste",
    "dias_reparto": [1, 4],
    "hora_corte": "18:00:00",
    "monto_minimo": "120000.00",
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.356368-03:00",
    "actualizado_en": "2026-12-03T10:31:16.356379-03:00",
}

_LECTURA_ZONAS = "**Quién:** ADMIN; el OPERADOR solo puede ver (filtra el panel por zona)."
_ESCRITURA_ZONAS = "**Quién:** solo ADMIN."
_DIAS = (
    "`dias_reparto` son los días de la semana en que se reparte: 0 = lunes … 5 = sábado. "
    "El corte de cada reparto es el día anterior a la `hora_corte` (RN-02), y "
    "`monto_minimo` es el pedido mínimo de la zona (RN-01)."
)

ZONAS = {
    "list": extend_schema(
        tags=[TAG_ZONAS],
        summary="Listar zonas",
        description=(
            "Todas las zonas, sin paginar (son pocas). `?activo=true` o `false` filtra por "
            "estado.\n\n" + _LECTURA_ZONAS
        ),
        parameters=[ZonaFiltroSerializer],
        examples=[respuesta("Zona Norte", ZONA_NORTE)],
    ),
    "create": extend_schema(
        tags=[TAG_ZONAS],
        summary="Crear una zona",
        description=(
            "Crea una zona de reparto activa. El nombre no se puede repetir y hace falta al "
            "menos un día de reparto.\n\n" + _DIAS + "\n\n" + _ESCRITURA_ZONAS
        ),
        request=ZonaEscrituraSerializer,
        responses={201: ZonaSerializer, **errores(400)},
        examples=[
            pedido(
                "Zona nueva",
                {
                    "nombre": "Zona Oeste",
                    "dias_reparto": [1, 4],
                    "hora_corte": "18:00",
                    "monto_minimo": "120000.00",
                },
                "Reparte martes y viernes; corte el día anterior a las 18:00.",
            ),
            respuesta("Creada", ZONA_NUEVA, status=201),
            error(
                400,
                "Datos inválidos",
                {
                    "nombre": ["Ya existe una zona con este nombre."],
                    "dias_reparto": ["Elegí al menos un día de reparto."],
                    "hora_corte": [
                        "Hora con formato erróneo. Use uno de los siguientes formatos en su "
                        "lugar: hh:mm[:ss[.uuuuuu]]."
                    ],
                    "monto_minimo": ["Asegúrese de que este valor es mayor o igual a 0."],
                },
            ),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_ZONAS],
        summary="Ver una zona",
        description="Detalle de una zona, activa o inactiva.\n\n" + _LECTURA_ZONAS,
        examples=[respuesta("Zona", ZONA_NORTE)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_ZONAS],
        summary="Editar una zona",
        description=(
            "Cambia solo los campos enviados. Los pedidos ya confirmados conservan su fecha "
            "de entrega.\n\n" + _DIAS + "\n\n" + _ESCRITURA_ZONAS
        ),
        request=ZonaEscrituraSerializer,
        responses={200: ZonaSerializer, **errores(400)},
        examples=[
            pedido("Subir el mínimo", {"monto_minimo": "135000.00"}),
            respuesta(
                "Editada",
                ZONA_NUEVA
                | {
                    "monto_minimo": "135000.00",
                    "actualizado_en": "2026-12-03T10:31:16.368212-03:00",
                },
            ),
            error(
                400, "Sin días de reparto", {"dias_reparto": ["Elegí al menos un día de reparto."]}
            ),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_ZONAS],
        summary="Desactivar una zona",
        description=(
            "Baja lógica (RN-09). No se puede si la zona tiene clientes activos: hay que "
            "pasarlos a otra zona o desactivarlos antes (409).\n\n" + _ESCRITURA_ZONAS
        ),
        request=None,
        responses={200: ZonaSerializer, **errores(409)},
        examples=[
            respuesta("Desactivada", ZONA_NUEVA | {"activo": False}),
            error(
                409,
                "RN-09: tiene clientes activos",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "No se puede desactivar la zona Zona Centro: tiene 4 cliente(s) "
                        "activo(s). Pasalos a otra zona o desactivalos primero."
                    ),
                },
            ),
        ],
    ),
    "activar": extend_schema(
        tags=[TAG_ZONAS],
        summary="Activar una zona",
        description="Deshace la baja lógica. Si ya estaba activa, no cambia nada.\n\n"
        + _ESCRITURA_ZONAS,
        request=None,
        responses=ZonaSerializer,
        examples=[respuesta("Activada", ZONA_NUEVA)],
    ),
}

# --- Clientes ----------------------------------------------------------------------------

CLIENTE = {
    "id": 57,
    "razon_social": "Aurelio Ferreyra",
    "nombre_fantasia": "Almacén Don Aurelio",
    "cuit": "20-29647813-0",
    "direccion": "Av. Colón 1842",
    "localidad": "Córdoba",
    "telefono": "351 555-0142",
    "zona": {"id": 19, "nombre": "Zona Centro"},
    "lista_precios": {"id": 22, "nombre": "Minorista"},
    "activo": True,
    "creado_en": "2026-12-03T10:11:42.208975-03:00",
    "actualizado_en": "2026-12-03T10:11:42.208985-03:00",
}
ALTA_CLIENTE = {
    "razon_social": "Gómez Hermanos S.R.L.",
    "nombre_fantasia": "Almacén Los Gómez",
    "cuit": "30-71987654-0",
    "direccion": "Av. Colón 1234",
    "localidad": "Córdoba",
    "telefono": "0351 456-7890",
    "zona": 19,
    "lista_precios": 1,
}
CLIENTE_NUEVO = ALTA_CLIENTE | {
    "id": 69,
    "zona": {"id": 19, "nombre": "Zona Centro"},
    "lista_precios": {"id": 1, "nombre": "General"},
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.402700-03:00",
    "actualizado_en": "2026-12-03T10:31:16.402711-03:00",
}

_ESCRITURA_CLIENTES = "**Quién:** solo ADMIN."
_ZONA_Y_LISTA = (
    "La zona define los días de reparto, el corte y el pedido mínimo (RN-01, RN-02); la "
    "lista, los precios que ve y paga (RN-05). Las dos tienen que estar activas (RN-09)."
)

CLIENTES = {
    "list": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Listar clientes",
        description=(
            "Comercios, activos e inactivos, paginados. Filtros: `search` (razón social, "
            "nombre de fantasía o CUIT), `zona`, `lista_precios` y `activo`.\n\n"
            "**Quién:** ADMIN y OPERADOR (solo lectura). El CLIENTE no lista: ve su comercio "
            "con `GET /api/v1/clientes/{id}/`."
        ),
        parameters=[ClienteFiltroSerializer],
        examples=[respuesta("Almacén Don Aurelio", CLIENTE)],
    ),
    "create": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Crear un cliente",
        description=(
            "Da de alta un comercio activo. El CUIT se valida con su dígito verificador, se "
            "guarda como XX-XXXXXXXX-X y no se puede repetir.\n\n"
            + _ZONA_Y_LISTA
            + "\n\nPara que el comercio pueda entrar, después se le crea un usuario CLIENTE "
            "(`POST /api/v1/usuarios/`).\n\n" + _ESCRITURA_CLIENTES
        ),
        request=ClienteEscrituraSerializer,
        responses={201: ClienteSerializer, **errores(400)},
        examples=[
            pedido("Comercio nuevo", ALTA_CLIENTE),
            respuesta("Creado", CLIENTE_NUEVO, status=201),
            error(
                400,
                "Datos inválidos",
                {
                    "razon_social": ["Este campo no puede estar en blanco."],
                    "cuit": ["El CUIT debe tener 11 dígitos, con o sin guiones (XX-XXXXXXXX-X)."],
                },
            ),
            error(
                400,
                "CUIT inválido",
                {"cuit": ["El CUIT no es válido: el dígito verificador no coincide."]},
            ),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Ver un cliente",
        description=(
            "Detalle de un comercio.\n\n**Quién:** ADMIN y OPERADOR, cualquiera; el CLIENTE, "
            "solo el suyo. Uno ajeno le responde 404, igual que uno inexistente (RN-12)."
        ),
        examples=[respuesta("Cliente", CLIENTE)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Editar un cliente",
        description=(
            "Cambia solo los campos enviados. Cambiar de zona o de lista no afecta los "
            "pedidos ya confirmados.\n\n" + _ZONA_Y_LISTA + "\n\n" + _ESCRITURA_CLIENTES
        ),
        request=ClienteEscrituraSerializer,
        responses={200: ClienteSerializer, **errores(400)},
        examples=[
            pedido("Cambiar el teléfono", {"telefono": "0351 456-0000"}),
            pedido("Cambiar la lista", {"lista_precios": 23}),
            respuesta(
                "Editado",
                CLIENTE_NUEVO
                | {
                    "telefono": "0351 456-0000",
                    "actualizado_en": "2026-12-03T10:31:16.419908-03:00",
                },
            ),
            error(
                400,
                "RN-09: lista inactiva",
                {
                    "lista_precios": [
                        "La lista de precios Lista vieja está inactiva: elegí una lista activa."
                    ]
                },
            ),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Desactivar un cliente",
        description=(
            "Baja lógica (RN-09): el comercio ya no puede hacer pedidos (403 RN-09 al "
            "intentarlo), pero sus pedidos anteriores quedan.\n\n" + _ESCRITURA_CLIENTES
        ),
        request=None,
        responses=ClienteSerializer,
        examples=[respuesta("Desactivado", CLIENTE_NUEVO | {"activo": False})],
    ),
    "activar": extend_schema(
        tags=[TAG_CLIENTES],
        summary="Activar un cliente",
        description=(
            "Deshace la baja lógica. No se puede si su zona o su lista de precios están "
            "inactivas (409 RN-09): hay que activarlas o cambiárselas antes.\n\n"
            + _ESCRITURA_CLIENTES
        ),
        request=None,
        responses={200: ClienteSerializer, **errores(409)},
        examples=[
            respuesta("Activado", CLIENTE_NUEVO),
            error(
                409,
                "RN-09: zona inactiva",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "No se puede activar Almacén Los Gómez: su zona Zona Oeste está "
                        "inactiva. Activá la zona o pasá el cliente a otra zona primero."
                    ),
                },
            ),
        ],
    ),
}
