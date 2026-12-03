"""Documentación OpenAPI de categorías, productos, listas de precios y catálogo (ver
core/esquema.py).

Los ejemplos son respuestas reales de la API con los datos demo (seed_demo).
"""

from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers

from core.esquema import (
    TAG_CATALOGO,
    TAG_LISTAS,
    TODOS_LOS_ROLES,
    error,
    errores,
    pedido,
    respuesta,
)

from .serializers import (
    CatalogoFiltroSerializer,
    CatalogoItemConStockSerializer,
    CategoriaEscrituraSerializer,
    CategoriaFiltroSerializer,
    CategoriaResumenSerializer,
    CategoriaSerializer,
    GuardarPreciosSerializer,
    ListaDelCatalogoSerializer,
    ListaPreciosEscrituraSerializer,
    ListaPreciosFiltroSerializer,
    ListaPreciosSerializer,
    PrecioDeListaSerializer,
    PreciosFiltroSerializer,
    ProductoEscrituraSerializer,
    ProductoFiltroSerializer,
    ProductoSerializer,
    StockSerializer,
)

_LECTURA = "**Quién:** ADMIN; el OPERADOR solo puede ver."
_SOLO_ADMIN = "**Quién:** solo ADMIN."

# --- Categorías --------------------------------------------------------------------------

CATEGORIA = {
    "id": 61,
    "nombre": "Almacén",
    "activo": True,
    "creado_en": "2026-12-03T10:11:42.131174-03:00",
    "actualizado_en": "2026-12-03T10:11:42.131185-03:00",
}
CATEGORIA_NUEVA = {
    "id": 67,
    "nombre": "Fiambres",
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.453040-03:00",
    "actualizado_en": "2026-12-03T10:31:16.453063-03:00",
}

CATEGORIAS = {
    "list": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Listar categorías",
        description=(
            "Todas las categorías, sin paginar. `?activo=true` o `false` filtra por estado.\n\n"
            + _LECTURA
        ),
        parameters=[CategoriaFiltroSerializer],
        examples=[respuesta("Almacén", CATEGORIA)],
    ),
    "create": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Crear una categoría",
        description="Crea una categoría activa. El nombre no se puede repetir.\n\n" + _SOLO_ADMIN,
        request=CategoriaEscrituraSerializer,
        responses={201: CategoriaSerializer, **errores(400)},
        examples=[
            pedido("Categoría nueva", {"nombre": "Fiambres"}),
            respuesta("Creada", CATEGORIA_NUEVA, status=201),
            error(400, "Nombre repetido", {"nombre": ["Ya existe una categoría con este nombre."]}),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Ver una categoría",
        description="Detalle de una categoría, activa o inactiva.\n\n" + _LECTURA,
        examples=[respuesta("Categoría", CATEGORIA)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Renombrar una categoría",
        description="Cambia el nombre, que no se puede repetir.\n\n" + _SOLO_ADMIN,
        request=CategoriaEscrituraSerializer,
        responses={200: CategoriaSerializer, **errores(400)},
        examples=[
            pedido("Nuevo nombre", {"nombre": "Fiambres y quesos"}),
            respuesta(
                "Renombrada",
                CATEGORIA_NUEVA
                | {
                    "nombre": "Fiambres y quesos",
                    "actualizado_en": "2026-12-03T10:31:16.464632-03:00",
                },
            ),
            error(400, "Nombre repetido", {"nombre": ["Ya existe una categoría con este nombre."]}),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Desactivar una categoría",
        description=(
            "Baja lógica (RN-09): sus productos dejan de verse en el catálogo. No se puede "
            "si tiene productos activos (409): hay que pasarlos a otra categoría o "
            "desactivarlos antes.\n\n" + _SOLO_ADMIN
        ),
        request=None,
        responses={200: CategoriaSerializer, **errores(409)},
        examples=[
            respuesta("Desactivada", CATEGORIA_NUEVA | {"activo": False}),
            error(
                409,
                "RN-09: tiene productos activos",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "No se puede desactivar la categoría Almacén: tiene 7 producto(s) "
                        "activo(s). Pasalos a otra categoría o desactivalos primero."
                    ),
                },
            ),
        ],
    ),
    "activar": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Activar una categoría",
        description="Deshace la baja lógica. Si ya estaba activa, no cambia nada.\n\n"
        + _SOLO_ADMIN,
        request=None,
        responses=CategoriaSerializer,
        examples=[respuesta("Activada", CATEGORIA_NUEVA)],
    ),
}

# --- Productos ---------------------------------------------------------------------------

PRODUCTO = {
    "id": 372,
    "codigo": "AL-101",
    "nombre": "Yerba mate suave 1 kg",
    "presentacion": "Bulto x 10",
    "categoria": {"id": 61, "nombre": "Almacén"},
    "stock_disponible": 272,
    "activo": True,
    "creado_en": "2026-12-03T10:11:42.134657-03:00",
    "actualizado_en": "2026-12-03T10:11:42.134678-03:00",
}
ALTA_PRODUCTO = {
    "codigo": "FI-201",
    "nombre": "Salame tandilero 1 kg",
    "presentacion": "Caja x 6",
    "categoria": 67,
    "stock_disponible": 40,
}
PRODUCTO_NUEVO = ALTA_PRODUCTO | {
    "id": 402,
    "categoria": {"id": 67, "nombre": "Fiambres"},
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.482189-03:00",
    "actualizado_en": "2026-12-03T10:31:16.482200-03:00",
}

PRODUCTOS = {
    "list": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Listar productos",
        description=(
            "Productos activos e inactivos, con su stock, paginados. Filtros: `search` "
            "(nombre o código), `categoria` y `activo`. Para armar un pedido se usa el "
            "catálogo (`GET /api/v1/catalogo/`), que trae los precios.\n\n"
            "**Quién:** ADMIN y OPERADOR. El CLIENTE ve los productos por el catálogo."
        ),
        parameters=[ProductoFiltroSerializer],
        examples=[respuesta("Yerba", PRODUCTO)],
    ),
    "create": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Crear un producto",
        description=(
            "Crea un producto activo. El código no se puede repetir, la categoría tiene que "
            "estar activa (RN-09) y el stock inicial es opcional (0 por defecto). Para que "
            "aparezca en el catálogo de un comercio, además necesita precio en su lista "
            "(RN-05).\n\n" + _SOLO_ADMIN
        ),
        request=ProductoEscrituraSerializer,
        responses={201: ProductoSerializer, **errores(400)},
        examples=[
            pedido("Producto nuevo", ALTA_PRODUCTO),
            respuesta("Creado", PRODUCTO_NUEVO, status=201),
            error(400, "Código repetido", {"codigo": ["Ya existe un producto con este código."]}),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Ver un producto",
        description="Detalle de un producto, activo o inactivo, con su stock.\n\n" + _LECTURA,
        examples=[respuesta("Producto", PRODUCTO)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Editar un producto",
        description=(
            "Cambia código, nombre, presentación o categoría (activa, RN-09). El stock no "
            "se edita acá: usar `POST /api/v1/productos/{id}/stock/`. Los pedidos ya "
            "confirmados conservan el precio que tenían (RN-05).\n\n" + _SOLO_ADMIN
        ),
        request=ProductoEscrituraSerializer,
        responses={200: ProductoSerializer, **errores(400)},
        examples=[
            pedido("Cambiar el nombre", {"nombre": "Salame tandilero 1 kg (feteado)"}),
            respuesta(
                "Editado",
                PRODUCTO_NUEVO
                | {
                    "nombre": "Salame tandilero 1 kg (feteado)",
                    "actualizado_en": "2026-12-03T10:31:16.495318-03:00",
                },
            ),
            error(
                400,
                "RN-09: categoría inactiva",
                {"categoria": ["La categoría Fiambres está inactiva: elegí una categoría activa."]},
            ),
            error(400, "Código repetido", {"codigo": ["Ya existe un producto con este código."]}),
        ],
    ),
    "stock": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Actualizar el stock",
        description=(
            "Reemplaza el stock disponible por el valor enviado (por ejemplo, después de "
            "contar el depósito o de recibir mercadería). Los pedidos confirmados ya "
            "reservaron lo suyo (RN-06): este número es lo que queda para pedir.\n\n"
            "**Quién:** ADMIN y OPERADOR."
        ),
        request=StockSerializer,
        responses={200: ProductoSerializer, **errores(400)},
        examples=[
            pedido("Stock nuevo", {"stock_disponible": 55}),
            respuesta(
                "Actualizado",
                PRODUCTO_NUEVO
                | {
                    "nombre": "Salame tandilero 1 kg (feteado)",
                    "stock_disponible": 55,
                    "actualizado_en": "2026-12-03T10:31:16.501843-03:00",
                },
            ),
            error(400, "Stock negativo", {"stock_disponible": ["El stock no puede ser negativo."]}),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Desactivar un producto",
        description=(
            "Baja lógica (RN-09): desaparece del catálogo y ya no se puede pedir, pero sigue "
            "en los pedidos que ya lo tienen.\n\n" + _SOLO_ADMIN
        ),
        request=None,
        responses=ProductoSerializer,
        examples=[respuesta("Desactivado", PRODUCTO_NUEVO | {"activo": False})],
    ),
    "activar": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Activar un producto",
        description=(
            "Deshace la baja lógica. No se puede si su categoría está inactiva (409 RN-09).\n\n"
            + _SOLO_ADMIN
        ),
        request=None,
        responses={200: ProductoSerializer, **errores(409)},
        examples=[
            respuesta("Activado", PRODUCTO_NUEVO),
            error(
                409,
                "RN-09: categoría inactiva",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "No se puede activar Salame tandilero 1 kg (feteado): su categoría "
                        "Fiambres y quesos está inactiva. Activá la categoría o pasá el "
                        "producto a otra categoría primero."
                    ),
                },
            ),
        ],
    ),
}

# --- Listas de precios -------------------------------------------------------------------

LISTA = {
    "id": 23,
    "nombre": "Mayorista",
    "activo": True,
    "creado_en": "2026-12-03T10:11:42.129647-03:00",
    "actualizado_en": "2026-12-03T10:11:42.129657-03:00",
}
LISTA_NUEVA = {
    "id": 25,
    "nombre": "Mayorista 2027",
    "activo": True,
    "creado_en": "2026-12-03T10:31:16.539850-03:00",
    "actualizado_en": "2026-12-03T10:31:16.539862-03:00",
}
_PreciosGuardados = inline_serializer(
    "PreciosGuardados",
    {
        "guardados": serializers.IntegerField(help_text="Precios cargados o cambiados."),
        "quitados": serializers.IntegerField(help_text="Productos quitados de la lista."),
    },
)

LISTAS = {
    "list": extend_schema(
        tags=[TAG_LISTAS],
        summary="Listar listas de precios",
        description=(
            "Todas las listas, sin paginar. `?activo=true` o `false` filtra por estado.\n\n"
            + _SOLO_ADMIN
        ),
        parameters=[ListaPreciosFiltroSerializer],
        examples=[respuesta("Mayorista", LISTA)],
    ),
    "create": extend_schema(
        tags=[TAG_LISTAS],
        summary="Crear una lista de precios",
        description=(
            "Crea una lista activa y vacía; los precios se cargan con `PATCH "
            "/api/v1/listas-precios/{id}/precios/`. El nombre no se puede repetir.\n\n"
            + _SOLO_ADMIN
        ),
        request=ListaPreciosEscrituraSerializer,
        responses={201: ListaPreciosSerializer, **errores(400)},
        examples=[
            pedido("Lista nueva", {"nombre": "Mayorista 2027"}),
            respuesta("Creada", LISTA_NUEVA, status=201),
            error(
                400,
                "Nombre repetido",
                {"nombre": ["Ya existe una lista de precios con este nombre."]},
            ),
        ],
    ),
    "retrieve": extend_schema(
        tags=[TAG_LISTAS],
        summary="Ver una lista de precios",
        description="Detalle de una lista, activa o inactiva.\n\n" + _SOLO_ADMIN,
        examples=[respuesta("Lista", LISTA)],
    ),
    "partial_update": extend_schema(
        tags=[TAG_LISTAS],
        summary="Renombrar una lista de precios",
        description="Cambia el nombre, que no se puede repetir.\n\n" + _SOLO_ADMIN,
        request=ListaPreciosEscrituraSerializer,
        responses={200: ListaPreciosSerializer, **errores(400)},
        examples=[
            pedido("Nuevo nombre", {"nombre": "Mayorista 2027 (enero)"}),
            respuesta(
                "Renombrada",
                LISTA_NUEVA
                | {
                    "nombre": "Mayorista 2027 (enero)",
                    "actualizado_en": "2026-12-03T10:31:16.551825-03:00",
                },
            ),
            error(
                400,
                "Nombre repetido",
                {"nombre": ["Ya existe una lista de precios con este nombre."]},
            ),
        ],
    ),
    "desactivar": extend_schema(
        tags=[TAG_LISTAS],
        summary="Desactivar una lista de precios",
        description=(
            "Baja lógica (RN-09). No se puede si está asignada a clientes activos (409): hay "
            "que asignarles otra lista o desactivarlos antes.\n\n" + _SOLO_ADMIN
        ),
        request=None,
        responses={200: ListaPreciosSerializer, **errores(409)},
        examples=[
            respuesta("Desactivada", LISTA_NUEVA | {"activo": False}),
            error(
                409,
                "RN-09: asignada a clientes activos",
                {
                    "codigo": "RN-09",
                    "detalle": (
                        "No se puede desactivar la lista General: está asignada a 7 "
                        "cliente(s) activo(s). Asignales otra lista o desactivalos primero."
                    ),
                },
            ),
        ],
    ),
    "activar": extend_schema(
        tags=[TAG_LISTAS],
        summary="Activar una lista de precios",
        description="Deshace la baja lógica. Si ya estaba activa, no cambia nada.\n\n"
        + _SOLO_ADMIN,
        request=None,
        responses=ListaPreciosSerializer,
        examples=[respuesta("Activada", LISTA_NUEVA)],
    ),
}

# Ver y guardar precios van directo sobre los métodos: extend_schema_view no puede
# apuntar al PATCH mapeado sobre la misma acción.
PRECIOS = extend_schema(
    tags=[TAG_LISTAS],
    summary="Ver los precios de una lista",
    description=(
        "Todos los productos con su precio en la lista, paginados. `precio` es null si "
        "el producto no está en la lista (RN-05: no aparece en el catálogo de los "
        "comercios de esa lista). Filtros: `search` (nombre o código) y `con_precio` "
        "(`true`: solo los que tienen; `false`: solo los que faltan).\n\n" + _SOLO_ADMIN
    ),
    parameters=[PreciosFiltroSerializer],
    responses=PrecioDeListaSerializer(many=True),
    examples=[
        respuesta(
            "Precios de la lista Mayorista",
            {"producto": PRODUCTO, "precio": "37200.00"},
            descripcion="`GET /api/v1/listas-precios/23/precios/?con_precio=true&search=yerba`",
        ),
        respuesta(
            "Producto sin precio",
            {
                "producto": {
                    "id": 250,
                    "codigo": "PR-003",
                    "nombre": "Aceite 900ml",
                    "presentacion": "Bulto x10",
                    "categoria": {"id": 40, "nombre": "Almacén (prueba)"},
                    "stock_disponible": 492,
                    "activo": True,
                    "creado_en": "2026-12-02T23:23:49.703554-03:00",
                    "actualizado_en": "2026-12-03T10:16:19.228755-03:00",
                },
                "precio": None,
            },
            descripcion="`?con_precio=false`: no aparece en el catálogo de esa lista.",
        ),
    ],
)
GUARDAR_PRECIOS = extend_schema(
    tags=[TAG_LISTAS],
    summary="Cargar, cambiar o quitar precios",
    description=(
        "Guarda varios precios de la lista a la vez, en una sola transacción: si un "
        "ítem es inválido, no se guarda ninguno. Un `precio` null quita el producto de "
        "la lista. Los pedidos ya confirmados conservan el precio con el que se "
        "confirmaron (RN-05).\n\n"
        "El 400 dice qué ítem falló: `precios` trae los errores por posición en la "
        "lista enviada (empezando en 0), solo de los que fallaron.\n\n" + _SOLO_ADMIN
    ),
    request=GuardarPreciosSerializer,
    responses={200: _PreciosGuardados, **errores(400)},
    examples=[
        pedido(
            "Un precio y una baja",
            {
                "precios": [
                    {"producto": 248, "precio": "41000.00"},
                    {"producto": 249, "precio": None},
                ]
            },
            "Carga el precio del 248 y quita el 249 de la lista.",
        ),
        respuesta(
            "Guardados",
            {"guardados": 1, "quitados": 0},
            descripcion="El 249 no estaba en la lista: no se quitó nada.",
        ),
        error(
            400,
            "Un ítem inválido",
            {"precios": {"0": {"precio": ["El precio tiene que ser mayor a 0."]}}},
        ),
    ],
)

# --- Catálogo ----------------------------------------------------------------------------


class ItemDelCatalogoDocSerializer(CatalogoItemConStockSerializer):
    """Solo para el esquema de la API: un producto del catálogo, con `stock_disponible`
    opcional porque el CLIENTE no lo recibe (la vista usa CatalogoItemSerializer o
    CatalogoItemConStockSerializer según el rol)."""

    stock_disponible = serializers.IntegerField(
        required=False, help_text="Solo para ADMIN y OPERADOR. El CLIENTE recibe `hay_stock`."
    )

    class Meta(CatalogoItemConStockSerializer.Meta):
        ref_name = "ItemDelCatalogo"
        read_only_fields = [
            c for c in CatalogoItemConStockSerializer.Meta.fields if c != "stock_disponible"
        ]


ITEM_CLIENTE = {
    "id": 376,
    "codigo": "AL-105",
    "nombre": "Aceite de girasol 1,5 L",
    "presentacion": "Caja x 12",
    "categoria": {"id": 61, "nombre": "Almacén"},
    "precio": "46800.00",
    "hay_stock": True,
}
_COMERCIO_INACTIVO = error(
    403,
    "RN-09: comercio inactivo",
    {
        "codigo": "RN-09",
        "detalle": (
            "Tu comercio Autoservicio Los Tilos está inactivo: no podés ver el catálogo ni "
            "hacer pedidos. Comunicate con la distribuidora."
        ),
    },
    "Un CLIENTE cuyo comercio, o su lista de precios, está inactivo.",
)
_LISTA_OBLIGATORIA = error(
    400,
    "Falta la lista (ADMIN y OPERADOR)",
    {"lista": ["Elegí una lista de precios."]},
)

CATALOGO = {
    "list": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Catálogo para armar pedidos",
        description=(
            "Productos que se pueden pedir, con su precio, paginados (HU-08): activos, de "
            "categoría activa y con precio en la lista (RN-05, RN-09). Filtros: `search`, "
            "`categoria` y `con_stock`.\n\n"
            "**Quién:** los tres roles.\n"
            "- **CLIENTE:** siempre ve la lista de su comercio (un `lista` que mande se "
            "ignora) y solo `hay_stock`, no la cantidad. Si su comercio o su lista están "
            "inactivos, 403 RN-09.\n"
            "- **ADMIN y OPERADOR:** eligen la lista con `?lista=` (obligatorio; las "
            "opciones salen de `GET /api/v1/catalogo/listas/`) y además ven "
            "`stock_disponible`."
        ),
        parameters=[CatalogoFiltroSerializer],
        responses={200: ItemDelCatalogoDocSerializer(many=True), **errores(400, 403)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            respuesta(
                "CLIENTE",
                ITEM_CLIENTE,
                descripcion="`GET /api/v1/catalogo/?search=aceite`",
            ),
            respuesta(
                "ADMIN u OPERADOR",
                ITEM_CLIENTE | {"precio": "42100.00", "stock_disponible": 148},
                descripcion="`GET /api/v1/catalogo/?lista=23&search=aceite`: con el stock.",
            ),
            _LISTA_OBLIGATORIA,
            _COMERCIO_INACTIVO,
        ],
    ),
    "categorias": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Categorías del catálogo",
        description=(
            "Las categorías que tienen al menos un producto visible en el catálogo de la "
            "lista, para el filtro. Misma regla de lista que el catálogo: el CLIENTE, la de "
            "su comercio; ADMIN y OPERADOR, `?lista=` obligatorio.\n\n"
            "**Quién:** los tres roles."
        ),
        parameters=[CatalogoFiltroSerializer(solo_lista=True)],
        responses={200: CategoriaResumenSerializer(many=True), **errores(400, 403)},
        extensions=TODOS_LOS_ROLES,
        examples=[
            respuesta("Almacén", {"id": 61, "nombre": "Almacén"}),
            _LISTA_OBLIGATORIA,
            _COMERCIO_INACTIVO,
        ],
    ),
    "listas": extend_schema(
        tags=[TAG_CATALOGO],
        summary="Listas para elegir en el catálogo",
        description=(
            "Las listas de precios, activas e inactivas, para elegir con cuál ver el "
            "catálogo. Es solo lectura: el ABM de listas es `/api/v1/listas-precios/`, solo "
            "ADMIN.\n\n"
            "**Quién:** ADMIN y OPERADOR. El CLIENTE no elige lista: ve la de su comercio."
        ),
        responses=ListaDelCatalogoSerializer(many=True),
        examples=[respuesta("Mayorista", {"id": 23, "nombre": "Mayorista", "activo": True})],
    ),
}
