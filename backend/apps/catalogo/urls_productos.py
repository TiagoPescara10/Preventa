"""Rutas de productos, montadas en /api/v1/productos/."""

from rest_framework.routers import SimpleRouter

from .views import ProductoViewSet

router = SimpleRouter()
router.register("", ProductoViewSet, basename="producto")

urlpatterns = router.urls
