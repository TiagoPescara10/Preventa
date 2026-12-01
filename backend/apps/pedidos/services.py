"""Reglas de negocio (RN-xx) de pedidos, aplicadas dentro de transacciones.

Las reglas lanzan core.exceptions.ReglaDeNegocioError (400) o ConflictoError (409).
Es la capa más testeada (tests/test_services.py).
"""

from django.db import connection

from .models import PREFIJO_NUMERO, PRIMER_NUMERO, ContadorPedidos


def siguiente_numero_pedido(prefijo: str = PREFIJO_NUMERO) -> str:
    """RN-14: devuelve el próximo número correlativo (A-1001, A-1002…).

    Se llama dentro de la transacción que crea el pedido. Bloquea la fila del contador
    hasta que esa transacción termina: una confirmación simultánea espera y toma el
    número siguiente. Si la transacción se revierte, el número se vuelve a usar, así
    que no quedan huecos.
    """
    if not connection.in_atomic_block:
        raise RuntimeError(
            "siguiente_numero_pedido() se tiene que llamar dentro de una transacción."
        )
    # La migración 0002 crea el contador; si falta (por ejemplo, en una base vaciada), se
    # crea acá. ignore_conflicts evita el error si otra transacción lo crea a la par.
    ContadorPedidos.objects.bulk_create(
        [ContadorPedidos(prefijo=prefijo, ultimo=PRIMER_NUMERO - 1)], ignore_conflicts=True
    )
    contador = ContadorPedidos.objects.select_for_update().get(prefijo=prefijo)
    contador.ultimo += 1
    contador.save(update_fields=["ultimo"])
    return f"{prefijo}-{contador.ultimo}"
