"""Endpoints técnicos compartidos."""

from django.http import JsonResponse
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@extend_schema(
    responses=inline_serializer("Health", {"status": serializers.CharField()}),
    auth=[],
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
