"""Rutas de categorías, montadas en /api/v1/categorias/."""

from rest_framework.routers import SimpleRouter

from .views import CategoriaViewSet

router = SimpleRouter()
router.register("", CategoriaViewSet, basename="categoria")

urlpatterns = router.urls
