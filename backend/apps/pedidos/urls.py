"""Rutas de pedidos, montadas bajo /api/v1/pedidos/."""

from rest_framework.routers import SimpleRouter

from .views import PedidoViewSet

router = SimpleRouter()
router.register("", PedidoViewSet, basename="pedido")

urlpatterns = router.urls
