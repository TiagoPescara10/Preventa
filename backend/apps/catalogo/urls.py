"""Rutas del catálogo para armar pedidos (HU-08), montadas bajo /api/v1/catalogo/."""

from rest_framework.routers import SimpleRouter

from .views import CatalogoViewSet

router = SimpleRouter()
router.register("", CatalogoViewSet, basename="catalogo")

urlpatterns = router.urls
