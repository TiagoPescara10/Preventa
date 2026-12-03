"""Configuración raíz de URLs: todas las rutas de la API están bajo /api/v1/."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from core.views import HealthDb, health

api_v1 = [
    path("health/", health, name="health"),
    path("health/db/", HealthDb.as_view(), name="health-db"),
    path("auth/", include("apps.usuarios.urls")),
    path("usuarios/", include("apps.usuarios.urls_gestion")),
    path("clientes/", include("apps.clientes.urls")),
    path("zonas/", include("apps.clientes.urls_zonas")),
    path("categorias/", include("apps.catalogo.urls_categorias")),
    path("productos/", include("apps.catalogo.urls_productos")),
    path("listas-precios/", include("apps.catalogo.urls_listas_precios")),
    path("catalogo/", include("apps.catalogo.urls")),
    path("pedidos/", include("apps.pedidos.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

# Errores fuera de DRF en JSON y sin datos internos (ver core/views.py).
handler404 = "core.views.no_encontrado"
handler500 = "core.views.error_interno"
