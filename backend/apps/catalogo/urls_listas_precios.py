"""Rutas de listas de precios y sus precios, montadas en /api/v1/listas-precios/."""

from rest_framework.routers import SimpleRouter

from .views import ListaPreciosViewSet

router = SimpleRouter()
router.register("", ListaPreciosViewSet, basename="lista-precios")

urlpatterns = router.urls
