"""Rutas de zonas de reparto, montadas en /api/v1/zonas/ (las de clientes están en urls.py)."""

from rest_framework.routers import SimpleRouter

from .views import ZonaViewSet

router = SimpleRouter()
router.register("", ZonaViewSet, basename="zona")

urlpatterns = router.urls
