"""Consultas de lectura reutilizables para clientes (filtros por rol, zona, fecha...)."""

from django.db.models import Q, QuerySet, Value
from django.db.models.functions import Replace

from apps.usuarios.models import Rol

from .models import Cliente, Zona


def listar_zonas(*, activo: bool | None = None) -> QuerySet[Zona]:
    """Zonas ordenadas por nombre. `activo` filtra por estado; None trae todas."""
    zonas = Zona.objects.all()
    if activo is not None:
        zonas = zonas.filter(activo=activo)
    return zonas


def nombre_de_zona_en_uso(nombre: str, *, excluir_id: int | None = None) -> bool:
    """True si otra zona ya usa `nombre`, sin distinguir mayúsculas."""
    zonas = Zona.objects.filter(nombre__iexact=nombre.strip())
    if excluir_id is not None:
        zonas = zonas.exclude(pk=excluir_id)
    return zonas.exists()


def contar_clientes_activos(zona: Zona) -> int:
    """Clientes activos de la zona (RN-09: con alguno, la zona no se puede desactivar)."""
    return zona.clientes.filter(activo=True).count()


def listar_clientes(
    *,
    busqueda: str | None = None,
    zona_id: int | None = None,
    lista_precios_id: int | None = None,
    activo: bool | None = None,
) -> QuerySet[Cliente]:
    """Clientes ordenados por nombre de fantasía, con su zona y su lista de precios.

    `busqueda` busca en razón social, nombre de fantasía o CUIT (sin distinguir mayúsculas).
    El CUIT se encuentra con o sin guiones.
    """
    clientes = Cliente.objects.select_related("zona", "lista_precios")
    if busqueda := (busqueda or "").strip():
        filtro = (
            Q(razon_social__icontains=busqueda)
            | Q(nombre_fantasia__icontains=busqueda)
            | Q(cuit__icontains=busqueda)
        )
        digitos = busqueda.replace("-", "")
        if digitos.isdigit():
            clientes = clientes.annotate(cuit_digitos=Replace("cuit", Value("-"), Value("")))
            filtro |= Q(cuit_digitos__contains=digitos)
        clientes = clientes.filter(filtro)
    if zona_id is not None:
        clientes = clientes.filter(zona_id=zona_id)
    if lista_precios_id is not None:
        clientes = clientes.filter(lista_precios_id=lista_precios_id)
    if activo is not None:
        clientes = clientes.filter(activo=activo)
    return clientes


def clientes_visibles_para(usuario) -> QuerySet[Cliente]:
    """Clientes que puede ver `usuario` (RN-12).

    ADMIN y OPERADOR ven todos; un CLIENTE solo su comercio, así un cliente ajeno da 404.
    """
    clientes = Cliente.objects.select_related("zona", "lista_precios")
    if usuario.rol == Rol.CLIENTE:
        return clientes.filter(pk=usuario.cliente_id) if usuario.cliente_id else clientes.none()
    return clientes


def cuit_en_uso(cuit: str, *, excluir_id: int | None = None) -> bool:
    """True si otro cliente ya tiene ese CUIT (ya normalizado)."""
    clientes = Cliente.objects.filter(cuit=cuit)
    if excluir_id is not None:
        clientes = clientes.exclude(pk=excluir_id)
    return clientes.exists()
