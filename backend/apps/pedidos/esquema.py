"""Documentación OpenAPI de pedidos, panel y consolidado (ver core/esquema.py).

Los ejemplos son respuestas reales de la API con los datos demo (seed_demo).
"""

from drf_spectacular.utils import extend_schema

from core.esquema import (
    TAG_PANEL,
    TAG_PEDIDOS,
    TODOS_LOS_ROLES,
    error,
    errores,
    pedido,
    respuesta,
)

from .serializers import (
    CambiarEstadoMasivoSerializer,
    CambiarEstadoSerializer,
    CancelarPedidoSerializer,
    ConsolidadoSerializer,
    CrearPedidoDocSerializer,
    FechaZonaFiltroSerializer,
    ModificarPedidoSerializer,
    PanelFiltroSerializer,
    PanelSerializer,
    PedidoFiltroSerializer,
    PedidoResumenSerializer,
    PedidoSerializer,
    ProximaEntregaFiltroSerializer,
    ProximaEntregaSerializer,
)

# --- Datos de ejemplo --------------------------------------------------------------------

ITEMS = [
    {"producto": 376, "cantidad": 3},
    {"producto": 379, "cantidad": 3},
    {"producto": 383, "cantidad": 3},
]
_ACEITE = {
    "producto": 376,
    "codigo": "AL-105",
    "nombre": "Aceite de girasol 1,5 L",
    "presentacion": "Caja x 12",
    "cantidad": 3,
    "precio_unitario": "42100.00",
    "subtotal": "126300.00",
}
_AGUA = {
    "producto": 379,
    "codigo": "BE-201",
    "nombre": "Agua mineral sin gas 2 L",
    "presentacion": "Pack x 6",
    "cantidad": 3,
    "precio_unitario": "7100.00",
    "subtotal": "21300.00",
}
_POMELO = {
    "producto": 383,
    "codigo": "BE-205",
    "nombre": "Agua saborizada pomelo 1,5 L",
    "presentacion": "Pack x 6",
    "cantidad": 3,
    "precio_unitario": "9800.00",
    "subtotal": "29400.00",
}
_CONFIRMADO_POR_CLIENTE = {
    "estado_anterior": None,
    "estado_nuevo": "CONFIRMADO",
    "usuario": "Natalia Ríos",
    "fecha": "2026-12-03T10:31:16.816965-03:00",
    "motivo": "",
}
PEDIDO_NUEVO = {
    "id": 368,
    "numero": "A-1337",
    "cliente": 58,
    "comercio": "Autoservicio Los Tilos",
    "zona": "Zona Norte",
    "monto_minimo": "120000.00",
    "fecha_entrega": "2026-12-04",
    "corte": "2026-12-03T16:00:00-03:00",
    "puede_modificar": True,
    "puede_cancelar": True,
    "estado": "CONFIRMADO",
    "total": "177000.00",
    "observaciones": "Entregar por la puerta de atrás.",
    "items": [_ACEITE, _AGUA, _POMELO],
    "historial": [_CONFIRMADO_POR_CLIENTE],
    "modificaciones": [],
}
_MODIFICACION = {
    "fecha": "2026-12-03T10:31:16.868753-03:00",
    "usuario": "Natalia Ríos",
    "total_anterior": "177000.00",
    "total_nuevo": "261200.00",
    "cambios": [{"antes": 3, "nombre": "Aceite de girasol 1,5 L", "despues": 5, "producto": 376}],
}
PEDIDO_MODIFICADO = PEDIDO_NUEVO | {
    "total": "261200.00",
    "items": [_ACEITE | {"cantidad": 5, "subtotal": "210500.00"}, _AGUA, _POMELO],
    "modificaciones": [_MODIFICACION],
}
PEDIDO_EN_PREPARACION = PEDIDO_MODIFICADO | {
    "puede_modificar": False,
    "puede_cancelar": False,
    "estado": "EN_PREPARACION",
    "historial": [
        _CONFIRMADO_POR_CLIENTE,
        {
            "estado_anterior": "CONFIRMADO",
            "estado_nuevo": "EN_PREPARACION",
            "usuario": "Diego Paz",
            "fecha": "2026-12-03T10:31:16.903542-03:00",
            "motivo": "",
        },
    ],
}
PEDIDO_CANCELADO = PEDIDO_EN_PREPARACION | {
    "estado": "CANCELADO",
    "historial": [
        *PEDIDO_EN_PREPARACION["historial"],
        {
            "estado_anterior": "EN_PREPARACION",
            "estado_nuevo": "CANCELADO",
            "usuario": "Laura Gómez",
            "fecha": "2026-12-03T10:31:16.946907-03:00",
            "motivo": "El comercio avisó que cierra por inventario.",
        },
    ],
}
RESUMEN = {
    "id": 357,
    "numero": "A-1326",
    "cliente": 57,
    "comercio": "Almacén Don Aurelio",
    "zona": "Zona Centro",
    "fecha_entrega": "2026-12-03",
    "estado": "CONFIRMADO",
    "total": "332000.00",
    "cantidad_items": 4,
}

# --- Errores de reglas (textos reales) ---------------------------------------------------

RN01 = error(
    400,
    "RN-01: no llega al mínimo",
    {
        "codigo": "RN-01",
        "detalle": "El pedido mínimo de Zona Norte es $ 120.000,00. Faltan $ 77.900,00.",
    },
)
RN05 = error(
    400,
    "RN-05: sin precio en la lista",
    {
        "codigo": "RN-05",
        "detalle": "Aceite 900ml no tiene precio en la lista del comercio: no se puede pedir.",
        "item": 250,
    },
)
RN06 = error(
    400,
    "RN-06: sin stock suficiente",
    {
        "codigo": "RN-06",
        "detalle": "Solo podés pedir hasta 2 bultos de Jabón en polvo 800 g.",
        "item": 387,
    },
    "`item` es el id del producto de la línea con problema.",
)
RN07_CANTIDAD = error(
    400,
    "RN-07: cantidad fuera de rango",
    {
        "codigo": "RN-07",
        "detalle": (
            "La cantidad de Aceite de girasol 1,5 L tiene que ser un número entero de 1 a 999."
        ),
        "item": 376,
    },
)
RN07_REPETIDO = error(
    400,
    "RN-07: producto repetido",
    {
        "codigo": "RN-07",
        "detalle": "Aceite de girasol 1,5 L está repetido en el pedido: dejalo en un solo renglón.",
        "item": 376,
    },
)
RN07_VACIO = error(
    400,
    "RN-07: sin productos",
    {"codigo": "RN-07", "detalle": "El pedido tiene que tener al menos un producto."},
)
RN09_COMERCIO = error(
    403,
    "RN-09: comercio inactivo",
    {
        "codigo": "RN-09",
        "detalle": (
            "El comercio Almacén Los Gómez está inactivo: no se pueden hacer pedidos a su "
            "nombre. Comunicate con la distribuidora."
        ),
    },
    "El comercio, o su lista de precios, está inactivo.",
)
RN04 = error(
    409,
    "RN-04: ya hay un pedido para esa fecha",
    {
        "codigo": "RN-04",
        "detalle": (
            "Ya hay un pedido para el viernes 4/12: el A-1337. Modificalo para agregar productos."
        ),
    },
)
SIN_CLIENTE = error(
    400,
    "Falta el comercio (ADMIN y OPERADOR)",
    {"cliente": ["Elegí el cliente del pedido."]},
)
RN10_TRANSICION = error(
    409,
    "RN-10: transición no permitida",
    {
        "codigo": "RN-10",
        "detalle": (
            "El pedido A-1337 está «En preparación»: no se puede pasar a «Entregado». Desde "
            "«En preparación» solo puede pasar a «Despachado» o «Cancelado»."
        ),
        "estado_actual": "EN_PREPARACION",
        "permitidos": ["DESPACHADO", "CANCELADO"],
    },
    "`estado_actual` y `permitidos` dicen a qué estados sí puede pasar.",
)
RN10_YA_CANCELADO = error(
    409,
    "RN-10: ya está cancelado",
    {
        "codigo": "RN-10",
        "detalle": "El pedido A-1337 ya está «Cancelado».",
        "estado_actual": "CANCELADO",
        "permitidos": [],
    },
)
RN03_MODIFICAR = error(
    409,
    "RN-03: ya no se puede modificar",
    {
        "codigo": "RN-03",
        "detalle": (
            "El pedido A-1337 está «En preparación»: solo se puede modificar mientras está "
            "«Confirmado»."
        ),
    },
    "No está CONFIRMADO o ya pasó el corte.",
)

FECHA_INVALIDA = error(
    400,
    "Fecha inválida",
    {
        "fecha": [
            "Fecha con formato erróneo. Use uno de los siguientes formatos en su lugar: YYYY-MM-DD."
        ]
    },
)

_ITEMS_ERRORES = [RN01, RN05, RN06, RN07_CANTIDAD, RN07_REPETIDO, RN07_VACIO]
_REGLAS_ITEMS = (
    "Reglas de los ítems:\n"
    "- **RN-07:** al menos un ítem, cantidades enteras de 1 a 999 bultos y cada producto "
    "una sola vez.\n"
    "- **RN-09 y RN-05:** cada producto existe, está activo (y su categoría) y tiene precio "
    "en la lista del comercio.\n"
    "- **RN-06:** no se pide más que el stock disponible; al confirmar, el stock se "
    "reserva.\n"
    "- **RN-01:** el total llega al pedido mínimo de la zona.\n"
    "- **RN-08:** precios, subtotales y total los calcula el servidor; los que se manden se "
    "ignoran.\n\n"
    "Si el error es de un ítem, la respuesta trae `item` con el id del producto."
)

# --- Pedidos -----------------------------------------------------------------------------

PEDIDOS = {
    "list": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Listar pedidos",
        description=(
            "Pedidos del más nuevo al más viejo, paginados. Filtros: `estado`, `fecha_desde` "
            "y `fecha_hasta` (de entrega). ADMIN y OPERADOR además filtran por `zona`, "
            "`cliente` y `search` (número o comercio).\n\n"
            "**Quién:** los tres roles. El CLIENTE ve solo los de su comercio (RN-12) y los "
            "filtros `zona`, `cliente` y `search` se le ignoran."
        ),
        parameters=[PedidoFiltroSerializer],
        responses=PedidoResumenSerializer(many=True),
        extensions=TODOS_LOS_ROLES,
        examples=[
            respuesta(
                "Pedidos confirmados",
                RESUMEN,
                descripcion="`GET /api/v1/pedidos/?estado=CONFIRMADO&search=almac`",
            )
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Ver un pedido",
        description=(
            "Detalle con ítems, historial de estados, modificaciones, corte y si todavía se "
            "puede modificar o cancelar (`puede_modificar`, `puede_cancelar`; RN-03 y "
            "RN-11, según el rol de quien pregunta).\n\n"
            "**Quién:** los tres roles. Un pedido de otro comercio le responde 404 al "
            "CLIENTE, igual que uno inexistente (RN-12)."
        ),
        responses=PedidoSerializer,
        extensions=TODOS_LOS_ROLES,
        examples=[respuesta("Pedido modificado", PEDIDO_MODIFICADO)],
    ),
    "create": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Confirmar un pedido",
        description=(
            "Confirma un pedido y lo asigna al próximo reparto de la zona cuyo corte no pasó "
            "(RN-02): si se pidió tarde, sale en el siguiente y `fecha_entrega` lo dice. "
            "Recibe un número correlativo (A-1001, A-1002…, RN-14).\n\n"
            "**Quién:**\n"
            "- **CLIENTE:** pide para su comercio (HU-09). Un `cliente` que mande se ignora.\n"
            "- **ADMIN y OPERADOR:** piden a nombre de un comercio; `cliente` es obligatorio "
            "(HU-11). El pedido registra quién lo cargó.\n\n"
            "Otras reglas: el comercio y su lista tienen que estar activos (403 RN-09) y no "
            "puede tener otro pedido no cancelado para la misma fecha (409 RN-04: se "
            "modifica el existente).\n\n" + _REGLAS_ITEMS
        ),
        request=CrearPedidoDocSerializer,
        responses={201: PedidoSerializer, **errores(400, 403, 409)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            pedido(
                "CLIENTE",
                {"items": ITEMS, "observaciones": "Entregar por la puerta de atrás."},
            ),
            pedido(
                "ADMIN u OPERADOR",
                {"cliente": 58, "items": ITEMS, "observaciones": ""},
                "A nombre del comercio 58.",
            ),
            respuesta("Confirmado", PEDIDO_NUEVO, status=201),
            *_ITEMS_ERRORES,
            SIN_CLIENTE,
            RN09_COMERCIO,
            RN04,
        ],
    ),
    "proxima_entrega": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Próxima entrega de un comercio",
        description=(
            "Para un pedido que se confirme ahora: fecha de entrega y corte (RN-02), pedido "
            "mínimo de la zona (RN-01) y el pedido que el comercio ya tiene para esa fecha, "
            "si lo hay (RN-04). El carrito lo usa para avisar antes de confirmar.\n\n"
            "**Quién:** los tres roles. El CLIENTE, para su comercio; ADMIN y OPERADOR "
            "mandan `?cliente=` (obligatorio). 403 RN-09 si el comercio o su lista están "
            "inactivos."
        ),
        parameters=[ProximaEntregaFiltroSerializer(context={"es_staff": True})],
        responses={200: ProximaEntregaSerializer, **errores(400, 403)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            respuesta(
                "Sin pedido para esa fecha",
                {
                    "fecha_entrega": "2026-12-04",
                    "corte": "2026-12-03T16:00:00-03:00",
                    "zona": "Zona Norte",
                    "monto_minimo": "120000.00",
                    "pedido_existente": None,
                },
            ),
            respuesta(
                "Ya tiene un pedido (RN-04)",
                {
                    "fecha_entrega": "2026-12-04",
                    "corte": "2026-12-03T16:00:00-03:00",
                    "zona": "Zona Norte",
                    "monto_minimo": "120000.00",
                    "pedido_existente": {"id": 358, "numero": "A-1327"},
                },
                descripcion="Para agregar productos, se modifica ese pedido.",
            ),
            SIN_CLIENTE,
            error(
                403,
                "RN-09: comercio inactivo",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "El comercio Autoservicio Los Tilos está inactivo: no se pueden hacer "
                        "pedidos a su nombre. Comunicate con la distribuidora."
                    ),
                },
            ),
        ],
    ),
    "items": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Modificar los productos de un pedido",
        description=(
            "Reemplaza los ítems del pedido por los enviados (HU-12). Solo mientras está "
            "CONFIRMADO y antes del corte (RN-03: si no, 409). Los ítems sin cambios "
            "conservan su precio y los nuevos o con otra cantidad toman el vigente (RN-05). "
            "El stock se ajusta solo por la diferencia (RN-06). El cambio queda en "
            "`modificaciones`.\n\n"
            "**Quién:** los tres roles; el CLIENTE, solo los de su comercio (uno ajeno da "
            "404).\n\n" + _REGLAS_ITEMS
        ),
        request=ModificarPedidoSerializer,
        responses={200: PedidoSerializer, **errores(400, 403, 409)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            pedido(
                "Subir el aceite a 5 bultos",
                {
                    "items": [
                        {"producto": 376, "cantidad": 5},
                        {"producto": 379, "cantidad": 3},
                        {"producto": 383, "cantidad": 3},
                    ]
                },
            ),
            respuesta("Modificado", PEDIDO_MODIFICADO),
            *_ITEMS_ERRORES,
            RN09_COMERCIO,
            RN03_MODIFICAR,
        ],
    ),
    "cancelar": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Cancelar un pedido",
        description=(
            "Cancela el pedido, devuelve el stock (RN-06) y deja el `motivo` en el "
            "historial.\n\n"
            "**Quién y cuándo:**\n"
            "- CONFIRMADO y antes del corte: los tres roles (el CLIENTE, los suyos), con "
            "motivo opcional (RN-03).\n"
            "- Pasado el corte, o EN_PREPARACION: solo ADMIN y con motivo (RN-11). El "
            "CLIENTE recibe 409 RN-03; el OPERADOR, 403 RN-11; sin motivo, 400 RN-11.\n"
            "- DESPACHADO o un estado final: nadie (409 RN-10)."
        ),
        request=CancelarPedidoSerializer,
        responses={200: PedidoSerializer, **errores(400, 403, 409)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            pedido("Antes del corte", {}, "El motivo es opcional."),
            pedido(
                "ADMIN, en preparación",
                {"motivo": "El comercio avisó que cierra por inventario."},
            ),
            respuesta("Cancelado", PEDIDO_CANCELADO),
            error(
                400,
                "RN-11: falta el motivo",
                {
                    "codigo": "RN-11",
                    "detalle": (
                        "Escribí el motivo de la cancelación: es obligatorio pasado el corte o "
                        "con el pedido en preparación."
                    ),
                },
            ),
            error(
                403,
                "RN-11: el OPERADOR no puede",
                {
                    "codigo": "RN-11",
                    "detalle": (
                        "Pasado el corte, o con el pedido en preparación, solo un "
                        "administrador puede cancelarlo."
                    ),
                },
            ),
            error(
                409,
                "RN-03: el CLIENTE ya no puede",
                {
                    "codigo": "RN-03",
                    "detalle": (
                        "El pedido A-1337 está «En preparación»: solo se puede cancelar "
                        "mientras está «Confirmado». Si necesitás cancelarlo, comunicate con "
                        "la distribuidora."
                    ),
                },
            ),
            RN10_YA_CANCELADO,
        ],
    ),
    "estado": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Cambiar el estado de un pedido",
        description=(
            "Avanza el pedido al `estado` indicado y lo registra en el historial con el "
            "usuario, la fecha y el `motivo` (opcional).\n\n"
            "Transiciones (RN-10): CONFIRMADO → EN_PREPARACION → DESPACHADO → ENTREGADO o "
            "NO_ENTREGADO. NO_ENTREGADO devuelve el stock (RN-06). Una transición que no "
            "está en el diagrama, o al mismo estado, responde 409 RN-10 con `estado_actual` "
            "y `permitidos`.\n\n"
            "Las cancelaciones no van por acá (400 RN-10): se hacen con `POST "
            "/api/v1/pedidos/{id}/cancelar/`, que aplica el corte, el rol y el motivo "
            "(RN-03 y RN-11).\n\n"
            "**Quién:** ADMIN y OPERADOR."
        ),
        request=CambiarEstadoSerializer,
        responses={200: PedidoSerializer, **errores(400, 409)},
        examples=[
            pedido("Pasar a preparación", {"estado": "EN_PREPARACION"}),
            pedido(
                "No entregado, con motivo",
                {"estado": "NO_ENTREGADO", "motivo": "El local estaba cerrado."},
            ),
            respuesta("En preparación", PEDIDO_EN_PREPARACION),
            error(
                400,
                "RN-10: cancelar por acá",
                {
                    "codigo": "RN-10",
                    "detalle": (
                        "Los pedidos se cancelan con «Cancelar pedido», que pide el motivo "
                        "cuando hace falta. El cambio de estado solo pasa pedidos a En "
                        "preparación, Despachado, Entregado o No entregado."
                    ),
                },
            ),
            RN10_TRANSICION,
        ],
    ),
    "estado_masivo": extend_schema(
        tags=[TAG_PEDIDOS],
        summary="Cambiar el estado de varios pedidos",
        description=(
            "Pasa varios pedidos al mismo `estado` a la vez (las acciones en lote del "
            "panel): todos o ninguno. Mismas reglas que el cambio de un pedido (RN-10).\n\n"
            "Si alguno no puede, responde 409 RN-10 con `pedidos`: todos los que fallan "
            "(id, número, estado actual y permitidos), y no cambia ninguno. Ids "
            "inexistentes, repetidos o más de 200 a la vez: 400.\n\n"
            "**Quién:** ADMIN y OPERADOR."
        ),
        request=CambiarEstadoMasivoSerializer,
        responses={200: PedidoResumenSerializer(many=True), **errores(400, 409)},
        examples=[
            pedido("Dos pedidos a preparación", {"ids": [35, 37], "estado": "EN_PREPARACION"}),
            respuesta(
                "Cambiados",
                {
                    "id": 35,
                    "numero": "A-1004",
                    "cliente": 17,
                    "comercio": "Almacén Doña Rosa",
                    "zona": "Zona Prueba Sur",
                    "fecha_entrega": "2026-12-04",
                    "estado": "EN_PREPARACION",
                    "total": "217000.00",
                    "cantidad_items": 3,
                },
                descripcion="Devuelve los pedidos cambiados, con su estado nuevo.",
            ),
            error(400, "Un id no existe", {"ids": ["No existen los pedidos 999999."]}),
            error(
                409,
                "RN-10: alguno no puede",
                {
                    "codigo": "RN-10",
                    "detalle": (
                        "El pedido A-1005 («Entregado») no puede pasar a «En preparación». "
                        "Sacalo de la selección para cambiar los demás. No se cambió ninguno."
                    ),
                    "pedidos": [
                        {
                            "id": 36,
                            "numero": "A-1005",
                            "estado_actual": "ENTREGADO",
                            "permitidos": [],
                        }
                    ],
                },
            ),
        ],
    ),
    # --- Panel ---------------------------------------------------------------------------
    "panel": extend_schema(
        tags=[TAG_PANEL],
        summary="Panel del día",
        description=(
            "Resumen del reparto de una fecha de entrega (HU-15): cantidad de pedidos, monto "
            "total y bultos a preparar (sin CANCELADO ni NO_ENTREGADO), cantidad por estado "
            "y los comercios activos de la zona que todavía no pidieron para esa fecha.\n\n"
            "Sin `fecha`, toma el próximo reparto. `zona` y `estado` son opcionales (`estado` "
            "filtra los totales, no `por_estado`). La tabla de pedidos es el listado con "
            "`?fecha_desde=<fecha>&fecha_hasta=<fecha>&zona=&estado=`.\n\n"
            "**Quién:** ADMIN y OPERADOR."
        ),
        parameters=[PanelFiltroSerializer],
        responses={200: PanelSerializer, **errores(400)},
        examples=[
            respuesta(
                "Zona Norte",
                {
                    "fecha": "2026-12-04",
                    "zona": 20,
                    "estado": None,
                    "cantidad_pedidos": 2,
                    "monto_total": "750300.00",
                    "bultos": 19,
                    "por_estado": {
                        "CONFIRMADO": 2,
                        "EN_PREPARACION": 0,
                        "DESPACHADO": 0,
                        "ENTREGADO": 0,
                        "NO_ENTREGADO": 0,
                        "CANCELADO": 3,
                    },
                    "clientes_sin_pedido": [
                        {
                            "id": 58,
                            "nombre_fantasia": "Autoservicio Los Tilos",
                            "razon_social": "Los Tilos Alimentos SRL",
                            "telefono": "351 555-0178",
                            "zona": "Zona Norte",
                        }
                    ],
                },
                descripcion="`GET /api/v1/pedidos/panel/?zona=20`",
            ),
            FECHA_INVALIDA,
        ],
    ),
    "consolidado": extend_schema(
        tags=[TAG_PANEL],
        summary="Consolidado de armado",
        description=(
            "Lo que hay que preparar para una fecha de entrega (HU-16, RN-13): la suma de "
            "las cantidades de cada producto de los pedidos CONFIRMADO y EN_PREPARACION, en "
            "una hoja por zona. Los cancelados no cuentan.\n\n"
            "Sin `fecha`, toma el próximo reparto, igual que el panel. Con `zona`, una sola "
            "hoja (aunque esté vacía); sin zona, una por cada zona con pedidos. Las filas van "
            "por categoría y nombre, como se recorre el depósito.\n\n"
            "**Quién:** ADMIN y OPERADOR."
        ),
        parameters=[FechaZonaFiltroSerializer],
        responses={200: ConsolidadoSerializer, **errores(400)},
        examples=[
            respuesta(
                "Zona Norte",
                {
                    "fecha": "2026-12-04",
                    "zona": 20,
                    "cantidad_pedidos": 2,
                    "total_bultos": 19,
                    "zonas": [
                        {
                            "zona": {"id": 20, "nombre": "Zona Norte"},
                            "cantidad_pedidos": 2,
                            "total_bultos": 19,
                            "filas": [
                                {
                                    "producto": 372,
                                    "codigo": "AL-101",
                                    "nombre": "Yerba mate suave 1 kg",
                                    "presentacion": "Bulto x 10",
                                    "categoria": "Almacén",
                                    "bultos": 4,
                                },
                                {
                                    "producto": 400,
                                    "codigo": "LA-602",
                                    "nombre": "Dulce de leche 400 g",
                                    "presentacion": "Caja x 12",
                                    "categoria": "Lácteos",
                                    "bultos": 2,
                                },
                            ],
                        }
                    ],
                },
                descripcion="`GET /api/v1/pedidos/consolidado/?zona=20` (filas recortadas).",
            ),
            FECHA_INVALIDA,
        ],
    ),
}
