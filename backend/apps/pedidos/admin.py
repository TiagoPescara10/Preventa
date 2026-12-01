"""Registro en el admin de Django de los modelos de pedidos.

Todo es de solo lectura: los pedidos, sus ítems, su estado y su historial cambian solo
por services.py, que aplica las reglas (stock, precios, transiciones, numeración). El
admin sirve para consultar.
"""

from django.contrib import admin

from .models import ContadorPedidos, HistorialEstado, ItemPedido, Pedido


class SoloLecturaMixin:
    """Sin alta, edición ni borrado: el admin muestra la vista de solo lectura."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ItemPedidoInline(SoloLecturaMixin, admin.TabularInline):
    model = ItemPedido
    fields = ["producto", "cantidad", "precio_unitario", "subtotal"]
    readonly_fields = fields
    extra = 0


class HistorialEstadoInline(SoloLecturaMixin, admin.TabularInline):
    model = HistorialEstado
    fields = ["fecha", "estado_anterior", "estado_nuevo", "usuario", "motivo"]
    readonly_fields = fields
    extra = 0


@admin.register(Pedido)
class PedidoAdmin(SoloLecturaMixin, admin.ModelAdmin):
    list_display = ["numero", "cliente", "zona", "fecha_entrega", "estado", "total"]
    list_filter = ["estado", "zona", "fecha_entrega"]
    search_fields = ["numero", "cliente__nombre_fantasia", "cliente__razon_social"]
    list_select_related = ["cliente", "zona"]
    date_hierarchy = "fecha_entrega"
    inlines = [ItemPedidoInline, HistorialEstadoInline]


@admin.register(ContadorPedidos)
class ContadorPedidosAdmin(SoloLecturaMixin, admin.ModelAdmin):
    list_display = ["prefijo", "ultimo"]
