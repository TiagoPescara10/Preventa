"""Registro en el admin de Django de los modelos de clientes."""

from django.contrib import admin

from .models import Cliente, Zona


@admin.register(Zona)
class ZonaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "dias_reparto", "hora_corte", "monto_minimo", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09
    # (no desactivar una zona con clientes activos).
    readonly_fields = ["activo"]


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nombre_fantasia", "razon_social", "cuit", "localidad", "zona", "activo"]
    list_filter = ["activo", "zona"]
    search_fields = ["nombre_fantasia", "razon_social", "cuit"]
    list_select_related = ["zona"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09.
    readonly_fields = ["activo"]

    def get_search_results(self, request, queryset, search_term):
        """El autocompletado del campo cliente del usuario solo sugiere comercios activos."""
        queryset, hay_duplicados = super().get_search_results(request, queryset, search_term)
        if (
            request.GET.get("model_name") == "usuario"
            and request.GET.get("field_name") == "cliente"
        ):
            queryset = queryset.filter(activo=True)
        return queryset, hay_duplicados

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # RN-09: solo se ofrecen zonas activas.
        if db_field.name == "zona":
            kwargs["queryset"] = Zona.objects.filter(activo=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
