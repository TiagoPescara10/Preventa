"""Consultas de lectura reutilizables para catalogo (filtros por rol, zona, fecha...)."""

from django.db.models import F, OuterRef, Q, QuerySet, Subquery

from .models import Categoria, ListaPrecios, Precio, Producto


def listar_categorias(*, activo: bool | None = None) -> QuerySet[Categoria]:
    """Categorías ordenadas por nombre. `activo` filtra por estado; None trae todas."""
    categorias = Categoria.objects.all()
    if activo is not None:
        categorias = categorias.filter(activo=activo)
    return categorias


def nombre_de_categoria_en_uso(nombre: str, *, excluir_id: int | None = None) -> bool:
    """True si otra categoría ya usa `nombre`, sin distinguir mayúsculas."""
    categorias = Categoria.objects.filter(nombre__iexact=nombre.strip())
    if excluir_id is not None:
        categorias = categorias.exclude(pk=excluir_id)
    return categorias.exists()


def contar_productos_activos(categoria: Categoria) -> int:
    """Productos activos de la categoría (RN-09: con alguno, no se puede desactivar)."""
    return categoria.productos.filter(activo=True).count()


def listar_productos(
    *,
    busqueda: str | None = None,
    categoria_id: int | None = None,
    activo: bool | None = None,
) -> QuerySet[Producto]:
    """Productos ordenados por nombre, con su categoría.

    `busqueda` busca en nombre o código, sin distinguir mayúsculas.
    """
    productos = Producto.objects.select_related("categoria")
    if busqueda := (busqueda or "").strip():
        productos = productos.filter(Q(nombre__icontains=busqueda) | Q(codigo__icontains=busqueda))
    if categoria_id is not None:
        productos = productos.filter(categoria_id=categoria_id)
    if activo is not None:
        productos = productos.filter(activo=activo)
    return productos


def codigo_en_uso(codigo: str, *, excluir_id: int | None = None) -> bool:
    """True si otro producto ya usa `codigo`, sin distinguir mayúsculas."""
    productos = Producto.objects.filter(codigo__iexact=codigo.strip())
    if excluir_id is not None:
        productos = productos.exclude(pk=excluir_id)
    return productos.exists()


# --- listas de precios ----------------------------------------------------------


def listar_listas_precios(*, activo: bool | None = None) -> QuerySet[ListaPrecios]:
    """Listas ordenadas por nombre. `activo` filtra por estado; None trae todas."""
    listas = ListaPrecios.objects.all()
    if activo is not None:
        listas = listas.filter(activo=activo)
    return listas


def nombre_de_lista_en_uso(nombre: str, *, excluir_id: int | None = None) -> bool:
    """True si otra lista ya usa `nombre`, sin distinguir mayúsculas."""
    listas = ListaPrecios.objects.filter(nombre__iexact=nombre.strip())
    if excluir_id is not None:
        listas = listas.exclude(pk=excluir_id)
    return listas.exists()


def contar_clientes_activos_de_lista(lista: ListaPrecios) -> int:
    """Clientes activos con esta lista (RN-09: con alguno, no se puede desactivar)."""
    return lista.clientes.filter(activo=True).count()


def precios_de_lista(
    lista: ListaPrecios,
    *,
    busqueda: str | None = None,
    con_precio: bool | None = None,
) -> QuerySet[Producto]:
    """Todos los productos, cada uno con su precio en `lista` (o None si no tiene).

    Incluye los productos sin precio para poder cargarlos. Cada producto trae
    `precio_en_lista` (Decimal o None). `busqueda` busca en nombre o código del
    producto; `con_precio` filtra los que tienen (True) o no tienen (False) precio.
    """
    precio = Precio.objects.filter(lista=lista, producto=OuterRef("pk")).values("precio")[:1]
    productos = listar_productos(busqueda=busqueda).annotate(precio_en_lista=Subquery(precio))
    if con_precio is not None:
        productos = productos.filter(precio_en_lista__isnull=not con_precio)
    return productos


def ids_de_productos_existentes(ids: set[int]) -> set[int]:
    """De `ids`, los que corresponden a productos existentes (una sola consulta)."""
    return set(Producto.objects.filter(pk__in=ids).values_list("pk", flat=True))


# --- catálogo (HU-08) -----------------------------------------------------------


def catalogo(
    lista: ListaPrecios,
    *,
    busqueda: str | None = None,
    categoria_id: int | None = None,
    solo_con_stock: bool = False,
) -> QuerySet[Producto]:
    """Productos que se pueden pedir con `lista` (RN-05, RN-09).

    Solo productos activos, de categoría activa y con precio en la lista. Cada uno trae
    `precio_en_lista`. `busqueda` busca en nombre o código; `solo_con_stock` deja los
    que tienen stock disponible.
    """
    productos = (
        listar_productos(busqueda=busqueda, categoria_id=categoria_id, activo=True)
        .filter(categoria__activo=True, precios__lista=lista)
        .annotate(precio_en_lista=F("precios__precio"))
    )
    if solo_con_stock:
        productos = productos.filter(stock_disponible__gt=0)
    return productos


def categorias_del_catalogo(lista: ListaPrecios) -> QuerySet[Categoria]:
    """Categorías con al menos un producto visible en el catálogo de `lista`."""
    visibles = catalogo(lista).values("categoria_id")
    return Categoria.objects.filter(pk__in=visibles)
