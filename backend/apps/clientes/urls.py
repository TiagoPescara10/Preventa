"""Rutas de clientes, montadas bajo /api/v1/clientes/ (las de zonas están en urls_zonas.py)."""

from rest_framework.routers import SimpleRouter

from .views import ClienteViewSet

router = SimpleRouter()
router.register("", ClienteViewSet, basename="cliente")

urlpatterns = router.urls
