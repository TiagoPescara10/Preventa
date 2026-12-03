"""Endpoints técnicos compartidos."""

from django.http import JsonResponse
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from core.esquema import TAG_SISTEMA, respuesta


@extend_schema(
    tags=[TAG_SISTEMA],
    summary="Chequeo de vida",
    description=(
        "Responde 200 si la API está levantada. Lo usan Render (health check del deploy) y "
        "el CI. No toca la base de datos.\n\n**Quién:** cualquiera (no requiere token)."
    ),
    responses=inline_serializer("Health", {"status": serializers.CharField()}),
    auth=[],
    examples=[respuesta("Funcionando", {"status": "ok"})],
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Chequeo de vida que usan Render y CI."""
    return Response({"status": "ok"})


# --- Errores fuera de DRF (handler404 y handler500 en config/urls.py) -------------------
# Con DEBUG=False, Django respondería con páginas HTML. La API responde JSON, igual que
# los errores de DRF, y nunca incluye la traza, la excepción ni datos internos: el detalle
# queda en los logs del servidor (LOGGING en settings).


def no_encontrado(request, exception=None):
    return JsonResponse({"detail": "No encontrado."}, status=404)


def error_interno(request):
    return JsonResponse(
        {"detail": "Ocurrió un error en el servidor. Intentá de nuevo en unos minutos."},
        status=500,
    )
