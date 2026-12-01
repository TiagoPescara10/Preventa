"""Tests de reglas de negocio de pedidos (test_rnXX_...). Se agregan con cada regla."""

import threading

import pytest
from django.db import connection, transaction

from apps.pedidos.models import ContadorPedidos
from apps.pedidos.services import siguiente_numero_pedido

# --- RN-14 · numeración ---------------------------------------------------------------


@pytest.mark.django_db
def test_rn14_dos_pedidos_seguidos_tienen_numeros_consecutivos():
    with transaction.atomic():
        primero = siguiente_numero_pedido()
    with transaction.atomic():
        segundo = siguiente_numero_pedido()

    assert (primero, segundo) == ("A-1001", "A-1002")


@pytest.mark.django_db
def test_rn14_una_transaccion_revertida_no_deja_hueco():
    class Revertir(Exception):
        pass

    with pytest.raises(Revertir), transaction.atomic():
        assert siguiente_numero_pedido() == "A-1001"
        raise Revertir

    with transaction.atomic():
        assert siguiente_numero_pedido() == "A-1001"


@pytest.mark.django_db
def test_rn14_crea_el_contador_si_no_existe():
    ContadorPedidos.objects.all().delete()

    with transaction.atomic():
        numero = siguiente_numero_pedido()

    assert numero == "A-1001"


@pytest.mark.django_db(transaction=True)
def test_rn14_fuera_de_una_transaccion_es_un_error_de_programacion():
    with pytest.raises(RuntimeError, match="transacción"):
        siguiente_numero_pedido()


@pytest.mark.django_db(transaction=True)
def test_rn14_no_hay_duplicados_con_creaciones_concurrentes():
    cantidad = 8
    largada = threading.Barrier(cantidad)
    numeros: list[str] = []
    errores: list[BaseException] = []

    def confirmar():
        try:
            largada.wait()
            with transaction.atomic():
                numero = siguiente_numero_pedido()
                # Mantiene el bloqueo un rato para que las demás tengan que esperar.
                threading.Event().wait(0.02)
            numeros.append(numero)
        except BaseException as error:  # noqa: BLE001 - se reporta en el hilo principal
            errores.append(error)
        finally:
            connection.close()

    hilos = [threading.Thread(target=confirmar) for _ in range(cantidad)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert errores == []
    assert sorted(numeros, key=lambda n: int(n.split("-")[1])) == [
        f"A-{n}" for n in range(1001, 1001 + cantidad)
    ]
