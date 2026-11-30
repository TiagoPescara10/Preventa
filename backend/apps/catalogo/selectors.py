"""Consultas de lectura reutilizables para catalogo (filtros por rol, zona, fecha...)."""

from django.db.models import Q, QuerySet

from .models import Categoria, Producto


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
