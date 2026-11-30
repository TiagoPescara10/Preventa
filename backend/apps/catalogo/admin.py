"""Registro en el admin de Django de los modelos de catalogo."""

from django.contrib import admin

from .models import Categoria, Producto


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
