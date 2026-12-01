"""Errores de reglas de negocio y el exception handler de DRF que los responde.

Los services lanzan ReglaDeNegocioError; el handler lo convierte en:
    400 / 403 / 409  {"codigo": "RN-xx", "detalle": "..."}

Si el error es de un ítem de un pedido, la respuesta agrega `item`: el id del producto de
ese ítem (en el carrito del frontend cada línea es un producto, así la encuentra directo).
"""

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class ReglaDeNegocioError(Exception):
    """La lanza services.py cuando se viola una regla de negocio (RN-xx).

    Usar status 400 para datos inválidos, 409 para conflictos con el estado actual y
    403 cuando la regla le impide la acción al usuario (por ejemplo, un cliente inactivo).
    `item` es el id del producto del ítem con problema, si corresponde.
    """

    def __init__(
        self,
        codigo: str,
        detalle: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        *,
        item: int | None = None,
    ):
        if status_code not in (
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_403_FORBIDDEN,
            status.HTTP_409_CONFLICT,
        ):
            raise ValueError("ReglaDeNegocioError solo admite status 400, 403 o 409")
        super().__init__(detalle)
        self.codigo = codigo
        self.detalle = detalle
        self.status_code = status_code
        self.item = item


class ConflictoError(ReglaDeNegocioError):
    """Atajo para un 409 Conflict."""

    def __init__(self, codigo: str, detalle: str):
        super().__init__(codigo, detalle, status.HTTP_409_CONFLICT)


class AccesoDenegadoError(ReglaDeNegocioError):
    """Atajo para un 403 Forbidden por una regla de negocio (con su código RN)."""

    def __init__(self, codigo: str, detalle: str):
        super().__init__(codigo, detalle, status.HTTP_403_FORBIDDEN)


def exception_handler(exc, context):
    if isinstance(exc, ReglaDeNegocioError):
        datos = {"codigo": exc.codigo, "detalle": exc.detalle}
        if exc.item is not None:
            datos["item"] = exc.item
        return Response(datos, status=exc.status_code)
    return drf_exception_handler(exc, context)
