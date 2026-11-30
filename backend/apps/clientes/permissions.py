"""Permisos propios de clientes."""

from rest_framework.permissions import SAFE_METHODS

from core.permissions import IsCliente


class ClienteVeSoloElSuyo(IsCliente):
    """Un usuario CLIENTE solo puede pedir el detalle de un cliente (RN-12).

    Qué cliente puede ver lo limita la vista con selectors.clientes_visibles_para:
    uno ajeno da 404. El listado y la escritura le dan 403.
    """

    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.method in SAFE_METHODS
            and getattr(view, "action", None) == "retrieve"
        )
