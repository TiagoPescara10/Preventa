"""Registro en el admin de Django de los modelos de clientes."""

from django.contrib import admin

from .models import Zona


@admin.register(Zona)
class ZonaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "dias_reparto", "hora_corte", "monto_minimo", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre"]
    # Activar y desactivar solo pasa por la API, que aplica la RN-09
    # (no desactivar una zona con clientes activos).
    readonly_fields = ["activo"]
