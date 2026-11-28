"""Rutas de gestión de usuarios, montadas en /api/v1/usuarios/ (las de auth están en urls.py)."""

from rest_framework.routers import SimpleRouter

from .views import UsuarioViewSet

router = SimpleRouter()
router.register("", UsuarioViewSet, basename="usuario")

urlpatterns = router.urls
