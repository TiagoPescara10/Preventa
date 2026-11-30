"""Registro en el admin de Django de los modelos de catalogo."""

from django.contrib import admin

from .models import Categoria, ListaPrecios, Precio, Producto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09
    # (no desactivar una categoría con productos activos).
    readonly_fields = ["activo"]


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nombre", "presentacion", "categoria", "stock_disponible", "activo"]
    list_filter = ["activo", "categoria"]
    search_fields = ["codigo", "nombre"]
    list_select_related = ["categoria"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09.
    readonly_fields = ["activo"]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # RN-09: solo se ofrecen categorías activas.
        if db_field.name == "categoria":
            kwargs["queryset"] = Categoria.objects.filter(activo=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(ListaPrecios)
class ListaPreciosAdmin(admin.ModelAdmin):
    list_display = ["nombre", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09
    # (no desactivar una lista asignada a clientes activos).
    readonly_fields = ["activo"]


@admin.register(Precio)
class PrecioAdmin(admin.ModelAdmin):
    list_display = ["producto", "lista", "precio", "actualizado_en"]
    list_filter = ["lista"]
    search_fields = ["producto__nombre", "producto__codigo"]
    list_select_related = ["producto", "lista"]
    raw_id_fields = ["producto"]
