"""Endpoints técnicos compartidos: los chequeos de vida y las respuestas de error fuera
de DRF."""

import logging
import math

from django.db import DatabaseError, connection
from django.db.migrations.recorder import MigrationRecorder
from django.http import JsonResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.exceptions import Throttled
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.esquema import TAG_SISTEMA, ErrorDetalleSerializer, error, errores, respuesta
from core.throttles import HealthDbPorIP, HealthDbTotal

logger = logging.getLogger(__name__)

DETALLE_BASE_CAIDA = "La base de datos no responde."


@extend_schema(
    tags=[TAG_SISTEMA],
    summary="Chequeo de vida",
    description=(
        "Responde 200 si la API está levantada. Lo usan el health check de Render y el CI. "
        "No toca la base de datos: así una base lenta o pausada no hace que Render reinicie "
        "la API. Para chequear la base está `GET /api/v1/health/db/`.\n\n"
        "**Quién:** cualquiera (no requiere token)."
    ),
    responses=inline_serializer("Health", {"status": serializers.CharField()}),
    auth=[],
    examples=[respuesta("Funcionando", {"status": "ok"})],
)
@api_view(["GET"])
@authentication_classes([])  # Un header Authorization no dispara la búsqueda del usuario.
@permission_classes([AllowAny])
def health(request):
    """Chequeo de vida del health check de Render y del CI. No consulta la base."""
    return Response({"status": "ok"})


class HealthDb(APIView):
    """Chequeo de la base: una consulta mínima, sin datos en la respuesta.

    Lo llama UptimeRobot cada 5 minutos. Así la API de Render no se duerme y la base de
    Supabase registra actividad, y no se pausa (docs/deploy.md).
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [HealthDbPorIP, HealthDbTotal]

    @extend_schema(
        tags=[TAG_SISTEMA],
        summary="Chequeo de la base de datos",
        description=(
            "Hace una consulta mínima a la base y responde 200 si contesta o 503 si no. No "
            "devuelve datos de la base ni el motivo del error, que queda en los logs.\n\n"
            "Lo llama UptimeRobot cada 5 minutos para que la API no se duerma en Render y "
            "la base no se pause en Supabase por falta de actividad. Tiene su propio límite "
            "de pedidos (por IP y en total): pasado el límite responde 429 sin consultar la "
            "base.\n\n**Quién:** cualquiera (no requiere token)."
        ),
        auth=[],
        responses={
            200: inline_serializer(
                "HealthDb",
                {"status": serializers.CharField(), "base": serializers.CharField()},
            ),
            503: OpenApiResponse(
                response=ErrorDetalleSerializer, description="La base no responde."
            ),
            **errores(429),
        },
        examples=[
            respuesta("Base funcionando", {"status": "ok", "base": "ok"}),
            error(503, "Base caída o pausada", {"detail": DETALLE_BASE_CAIDA}),
            error(
                429,
                "Demasiados chequeos",
                {"detail": "Demasiados chequeos de la base. Probá de nuevo en 60 segundos."},
            ),
        ],
    )
    def get(self, request):
        try:
            # Una consulta mínima por el ORM a la tabla de migraciones de Django: existe
            # siempre después de `migrate` y no tiene datos del negocio.
            MigrationRecorder(connection).migration_qs.exists()
        except DatabaseError:
            logger.exception("El chequeo de la base falló.")
            return Response(
                {"detail": DETALLE_BASE_CAIDA}, status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        return Response({"status": "ok", "base": "ok"})

    def throttled(self, request, wait):
        """429 con el mensaje en castellano y el header Retry-After."""
        segundos = max(1, math.ceil(wait)) if wait else None
        unidad = "segundo" if segundos == 1 else "segundos"
        espera = f" Probá de nuevo en {segundos} {unidad}." if segundos else ""
        # Sin pasar `wait` al constructor: DRF le agregaría al mensaje otra frase con la
        # espera. Con el atributo alcanza para el header Retry-After.
        excepcion = Throttled(detail=f"Demasiados chequeos de la base.{espera}")
        excepcion.wait = segundos
        raise excepcion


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
