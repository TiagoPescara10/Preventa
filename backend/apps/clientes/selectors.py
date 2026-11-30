"""Consultas de lectura reutilizables para clientes (filtros por rol, zona, fecha...)."""

from django.db.models import QuerySet

from .models import Zona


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
    """Clientes activos de la zona (RN-09).

    TODO(HU-05): cuando exista el modelo Cliente, devolver
    `zona.clientes.filter(activo=True).count()`. Hasta entonces ninguna zona tiene clientes.
    """
    return 0
