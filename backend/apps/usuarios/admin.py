from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Q

from apps.clientes.models import Cliente

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    ordering = ["email"]
    list_display = ["email", "nombre", "rol", "is_active"]
    list_filter = ["rol", "is_active"]
    search_fields = ["email", "nombre"]
    autocomplete_fields = ["cliente"]

    def get_form(self, request, obj=None, **kwargs):
        """RN-09: el campo cliente solo acepta comercios activos.

        Al editar se conserva el comercio actual aunque se haya desactivado, para poder
        guardar otros cambios sin desvincular al usuario.
        """
        form = super().get_form(request, obj, **kwargs)
        campo = form.base_fields.get("cliente")
        if campo is not None:
            actual = obj.cliente_id if obj else None
            campo.queryset = Cliente.objects.filter(Q(activo=True) | Q(pk=actual))
            campo.error_messages["invalid_choice"] = (
                "Elegí un comercio activo: el elegido está inactivo o no existe."
            )
        return form

    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Datos", {"fields": ["nombre", "rol", "cliente"]}),
        ("Permisos", {"fields": ["is_active", "is_staff", "is_superuser", "groups"]}),
        ("Fechas", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (
            None,
            {
                "classes": ["wide"],
                "fields": ["email", "nombre", "rol", "cliente", "password1", "password2"],
            },
        ),
    ]
