"""Tests del cambio de estado de pedidos (HU-13): RN-10 y la devolución de stock de RN-06.

Primero el servicio (cambiar_estado y cambiar_estado_masivo), después la concurrencia y al
final los endpoints. Las transiciones esperadas se escriben a mano (no se leen de
TRANSICIONES): así un error en la tabla del modelo también hace fallar los tests.

Escenario: yerba con 50 bultos y aceite con 5. Cada pedido tiene 4 yerbas y 3 aceites
(ya reservados: el stock de la fábrica es lo que quedó después de reservar).
"""

import threading
from contextlib import suppress
from datetime import UTC, datetime
from itertools import product
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalogo.tests.factories import ProductoFactory
from apps.pedidos import services
from apps.pedidos.models import EstadoPedido, HistorialEstado, Pedido
from apps.pedidos.tests.factories import ItemPedidoFactory, PedidoFactory
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory
from core.exceptions import ReglaDeNegocioError

C = EstadoPedido.CONFIRMADO
P = EstadoPedido.EN_PREPARACION
D = EstadoPedido.DESPACHADO
E = EstadoPedido.ENTREGADO
N = EstadoPedido.NO_ENTREGADO
X = EstadoPedido.CANCELADO

# RN-10: el diagrama de la especificación, sin las cancelaciones (van en el próximo PR).
VALIDAS = [(C, P), (P, D), (D, E), (D, N)]
# Lo que el 409 informa como permitido desde cada estado (incluye la cancelación, que es
# una transición del diagrama aunque todavía no se haga por acá).
PERMITIDOS = {
    C: ["EN_PREPARACION", "CANCELADO"],
    P: ["DESPACHADO", "CANCELADO"],
    D: ["ENTREGADO", "NO_ENTREGADO"],
    E: [],
    N: [],
    X: [],
}
INVALIDAS = [
    (actual, nuevo)
    for actual, nuevo in product(EstadoPedido, EstadoPedido)
    if nuevo != X and (actual, nuevo) not in VALIDAS
]
MOMENTO = datetime(2026, 12, 8, 13, 30, tzinfo=UTC)


def armar_escenario():
    return SimpleNamespace(
        operador=UsuarioFactory(rol=Rol.OPERADOR, nombre="Marta Operadora"),
        admin=UsuarioFactory(rol=Rol.ADMIN, nombre="Raúl Admin"),
        yerba=ProductoFactory(nombre="Yerba Playadito 1 kg", stock_disponible=50),
        aceite=ProductoFactory(nombre="Aceite Cocinero 1,5 L", stock_disponible=5),
    )


@pytest.fixture
def e(db):
    return armar_escenario()


def nuevo_pedido(e, estado=C):
    pedido = PedidoFactory(estado=estado)
    ItemPedidoFactory(pedido=pedido, producto=e.yerba, cantidad=4)
    ItemPedidoFactory(pedido=pedido, producto=e.aceite, cantidad=3)
    return pedido


def stock(producto):
    producto.refresh_from_db()
    return producto.stock_disponible


def cambiar(pedido, estado, usuario, **kwargs):
    return services.cambiar_estado(pedido, estado, usuario, **kwargs)


# --- transiciones válidas ---------------------------------------------------------------


@pytest.mark.parametrize(("actual", "nuevo"), VALIDAS)
def test_rn10_cada_transicion_valida_cambia_el_estado_y_deja_historial(e, actual, nuevo):
    pedido = nuevo_pedido(e, actual)

    resultado = cambiar(pedido, nuevo, e.operador, motivo="  Ruta 2  ", momento=MOMENTO)

    pedido.refresh_from_db()
    assert resultado.estado == pedido.estado == nuevo
    cambio = HistorialEstado.objects.get(pedido=pedido)
    assert (cambio.estado_anterior, cambio.estado_nuevo) == (actual, nuevo)
    assert (cambio.usuario, cambio.fecha, cambio.motivo) == (e.operador, MOMENTO, "Ruta 2")


def test_rn10_el_admin_tambien_avanza_estados(e):
    pedido = nuevo_pedido(e)

    cambiar(pedido, P, e.admin)

    assert HistorialEstado.objects.get(pedido=pedido).usuario == e.admin


def test_rn10_recorrido_completo_hasta_entregado_deja_todo_el_historial(e):
    pedido = nuevo_pedido(e)

    for estado in (P, D, E):
        cambiar(pedido, estado, e.operador)

    pares = list(
        HistorialEstado.objects.filter(pedido=pedido)
        .order_by("id")
        .values_list("estado_anterior", "estado_nuevo")
    )
    assert pares == [(C, P), (P, D), (D, E)]


def test_rn10_sin_motivo_queda_vacio(e):
    pedido = nuevo_pedido(e)

    cambiar(pedido, P, e.operador, motivo=None)

    assert HistorialEstado.objects.get(pedido=pedido).motivo == ""


# --- transiciones inválidas --------------------------------------------------------------


@pytest.mark.parametrize(("actual", "nuevo"), INVALIDAS)
def test_rn10_cada_transicion_invalida_da_409_y_no_cambia_nada(e, actual, nuevo):
    pedido = nuevo_pedido(e, actual)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, nuevo, e.operador)

    assert (error.value.codigo, error.value.status_code) == ("RN-10", 409)
    assert error.value.extra == {"estado_actual": actual, "permitidos": PERMITIDOS[actual]}
    pedido.refresh_from_db()
    assert pedido.estado == actual
    assert not HistorialEstado.objects.filter(pedido=pedido).exists()
    assert (stock(e.yerba), stock(e.aceite)) == (50, 5)


def test_rn10_entregado_a_confirmado_explica_que_es_un_estado_final(e):
    pedido = nuevo_pedido(e, E)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, C, e.operador)

    assert error.value.detalle == (
        f"El pedido {pedido.numero} está «Entregado»: no se puede pasar a «Confirmado». "
        "«Entregado» es un estado final."
    )


def test_rn10_saltear_un_estado_dice_a_cuales_puede_pasar(e):
    pedido = nuevo_pedido(e, C)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, D, e.operador)

    assert error.value.detalle == (
        f"El pedido {pedido.numero} está «Confirmado»: no se puede pasar a «Despachado». "
        "Desde «Confirmado» solo puede pasar a «En preparación» o «Cancelado»."
    )


def test_rn10_pasar_al_mismo_estado_es_409(e):
    pedido = nuevo_pedido(e, P)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, P, e.operador)

    assert error.value.status_code == 409
    assert error.value.detalle == f"El pedido {pedido.numero} ya está «En preparación»."


@pytest.mark.parametrize("actual", list(EstadoPedido))
def test_las_cancelaciones_no_se_hacen_por_el_cambio_de_estado(e, actual):
    pedido = nuevo_pedido(e, actual)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, X, e.admin, motivo="El cliente cerró")

    assert (error.value.codigo, error.value.status_code) == ("RN-10", 400)
    assert "Los pedidos se cancelan con «Cancelar pedido»" in error.value.detalle
    pedido.refresh_from_db()
    assert pedido.estado == actual
    assert (stock(e.yerba), stock(e.aceite)) == (50, 5)


# --- permisos ----------------------------------------------------------------------------


def test_rn10_un_cliente_no_puede_cambiar_el_estado(e):
    pedido = nuevo_pedido(e)
    cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=pedido.cliente)

    with pytest.raises(ReglaDeNegocioError) as error:
        cambiar(pedido, P, cliente)

    assert (error.value.codigo, error.value.status_code) == ("RN-10", 403)
    pedido.refresh_from_db()
    assert pedido.estado == C
    assert not HistorialEstado.objects.exists()


def test_rn10_un_cliente_tampoco_en_el_masivo(e):
    pedido = nuevo_pedido(e)
    cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=pedido.cliente)

    with pytest.raises(ReglaDeNegocioError) as error:
        services.cambiar_estado_masivo([pedido.pk], P, cliente)

    assert error.value.status_code == 403
    pedido.refresh_from_db()
    assert pedido.estado == C


# --- RN-06: stock ------------------------------------------------------------------------


def test_rn06_no_entregado_devuelve_el_stock(e):
    pedido = nuevo_pedido(e, D)

    cambiar(pedido, N, e.operador, motivo="Local cerrado")

    assert (stock(e.yerba), stock(e.aceite)) == (54, 8)


@pytest.mark.parametrize(("actual", "nuevo"), [t for t in VALIDAS if t[1] != N])
def test_rn06_los_demas_cambios_no_tocan_el_stock(e, actual, nuevo):
    pedido = nuevo_pedido(e, actual)

    cambiar(pedido, nuevo, e.operador)

    assert (stock(e.yerba), stock(e.aceite)) == (50, 5)


def test_rn06_no_entregado_devuelve_solo_lo_de_ese_pedido(e):
    pedido = nuevo_pedido(e, D)
    nuevo_pedido(e, D)  # otro pedido con los mismos productos: no se toca

    cambiar(pedido, N, e.operador)

    assert (stock(e.yerba), stock(e.aceite)) == (54, 8)


def test_rn06_masivo_no_entregado_suma_lo_de_todos_los_pedidos(e):
    pedidos = [nuevo_pedido(e, D) for _ in range(3)]

    services.cambiar_estado_masivo([p.pk for p in pedidos], N, e.operador)

    assert (stock(e.yerba), stock(e.aceite)) == (62, 14)


# --- cambio masivo -----------------------------------------------------------------------


def test_masivo_cambia_todos_y_deja_un_historial_por_pedido(e):
    pedidos = [nuevo_pedido(e) for _ in range(3)]

    resultado = services.cambiar_estado_masivo(
        [p.pk for p in reversed(pedidos)], P, e.operador, momento=MOMENTO
    )

    assert sorted(p.pk for p in resultado) == sorted(p.pk for p in pedidos)
    assert set(Pedido.objects.values_list("estado", flat=True)) == {P}
    historial = HistorialEstado.objects.order_by("pedido_id")
    assert [(h.pedido_id, h.estado_anterior, h.estado_nuevo) for h in historial] == [
        (p.pk, C, P) for p in pedidos
    ]
    assert {(h.usuario, h.fecha) for h in historial} == {(e.operador, MOMENTO)}


def test_masivo_si_uno_no_puede_no_cambia_ninguno_y_lista_todos_los_que_fallan(e):
    bien = nuevo_pedido(e, C)
    despachado = nuevo_pedido(e, D)
    otro_bien = nuevo_pedido(e, C)
    entregado = nuevo_pedido(e, E)

    with pytest.raises(ReglaDeNegocioError) as error:
        services.cambiar_estado_masivo(
            [entregado.pk, bien.pk, despachado.pk, otro_bien.pk], P, e.operador
        )

    assert (error.value.codigo, error.value.status_code) == ("RN-10", 409)
    assert error.value.extra == {
        "pedidos": [
            {
                "id": despachado.pk,
                "numero": despachado.numero,
                "estado_actual": D,
                "permitidos": ["ENTREGADO", "NO_ENTREGADO"],
            },
            {
                "id": entregado.pk,
                "numero": entregado.numero,
                "estado_actual": E,
                "permitidos": [],
            },
        ]
    }
    assert error.value.detalle == (
        f"2 pedidos no pueden pasar a «En preparación»: {despachado.numero} («Despachado») "
        f"y {entregado.numero} («Entregado»). Sacalos de la selección para cambiar los "
        "demás. No se cambió ninguno."
    )
    estados = dict(Pedido.objects.values_list("pk", "estado"))
    assert estados == {bien.pk: C, despachado.pk: D, otro_bien.pk: C, entregado.pk: E}
    assert not HistorialEstado.objects.exists()


def test_masivo_con_un_solo_rechazado_lo_nombra(e):
    bien = nuevo_pedido(e, C)
    ya_en_preparacion = nuevo_pedido(e, P)

    with pytest.raises(ReglaDeNegocioError) as error:
        services.cambiar_estado_masivo([bien.pk, ya_en_preparacion.pk], P, e.operador)

    assert error.value.detalle == (
        f"El pedido {ya_en_preparacion.numero} («En preparación») no puede pasar a "
        "«En preparación». Sacalo de la selección para cambiar los demás. "
        "No se cambió ninguno."
    )
    assert [p["id"] for p in error.value.extra["pedidos"]] == [ya_en_preparacion.pk]


def test_masivo_no_entregado_con_un_rechazado_no_devuelve_stock(e):
    despachado = nuevo_pedido(e, D)
    confirmado = nuevo_pedido(e, C)

    with pytest.raises(ReglaDeNegocioError):
        services.cambiar_estado_masivo([despachado.pk, confirmado.pk], N, e.operador)

    assert (stock(e.yerba), stock(e.aceite)) == (50, 5)
    despachado.refresh_from_db()
    assert despachado.estado == D


def test_masivo_rechaza_cancelaciones(e):
    pedido = nuevo_pedido(e)

    with pytest.raises(ReglaDeNegocioError) as error:
        services.cambiar_estado_masivo([pedido.pk], X, e.admin)

    assert error.value.status_code == 400


def test_masivo_bloquea_los_pedidos_en_orden_de_id(e):
    """Orden de los bloqueos: así dos cambios masivos con los mismos pedidos en distinto
    orden se ponen en fila en vez de esperarse en cruz (deadlock)."""
    pedidos = [nuevo_pedido(e) for _ in range(3)]

    with CaptureQueriesContext(connection) as consultas:
        services.cambiar_estado_masivo([p.pk for p in reversed(pedidos)], P, e.operador)

    bloqueos = [
        q["sql"]
        for q in consultas.captured_queries
        if "FOR UPDATE" in q["sql"] and q["sql"].split(" FROM ")[1].startswith('"pedidos_pedido"')
    ]
    assert len(bloqueos) == 1
    assert 'ORDER BY "pedidos_pedido"."id" ASC' in bloqueos[0]


# --- concurrencia ------------------------------------------------------------------------


def _en_paralelo(tareas, monkeypatch):
    """Corre las tareas a la vez y devuelve (resultados, errores de regla).

    Igual que en test_crear_pedido.py, fuerza la carrera con una barrera entre leer el
    estado y guardarlo (en la validación de la transición). Sin el bloqueo del pedido,
    las dos transacciones leen el mismo estado y siguen juntas; con el bloqueo, solo
    llega la que lo tiene, la barrera vence a los 2 segundos y la otra lee el estado nuevo.
    """
    original = services._no_pueden_cambiar
    punto_de_carrera = threading.Barrier(len(tareas), timeout=2)

    def en_carrera(*args, **kwargs):
        with suppress(threading.BrokenBarrierError):
            punto_de_carrera.wait()
        return original(*args, **kwargs)

    monkeypatch.setattr(services, "_no_pueden_cambiar", en_carrera)
    largada = threading.Barrier(len(tareas))
    resultados, errores, inesperados = [], [], []

    def correr(tarea):
        try:
            largada.wait()
            resultados.append(tarea())
        except ReglaDeNegocioError as error:
            errores.append(error)
        except BaseException as error:  # noqa: BLE001 - se reporta en el hilo principal
            inesperados.append(error)
        finally:
            connection.close()

    hilos = [threading.Thread(target=correr, args=(t,)) for t in tareas]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)
    assert inesperados == []
    return resultados, errores


@pytest.mark.django_db(transaction=True)
def test_rn10_dos_operadores_cambian_el_mismo_pedido_a_la_vez(monkeypatch):
    e = armar_escenario()
    otro_operador = UsuarioFactory(rol=Rol.OPERADOR)
    pedido = nuevo_pedido(e)

    resultados, errores = _en_paralelo(
        [lambda: cambiar(pedido, P, e.operador), lambda: cambiar(pedido, P, otro_operador)],
        monkeypatch,
    )

    assert len(resultados) == 1
    assert [(err.codigo, err.status_code) for err in errores] == [("RN-10", 409)]
    assert errores[0].detalle == f"El pedido {pedido.numero} ya está «En preparación»."
    assert HistorialEstado.objects.filter(pedido=pedido).count() == 1


@pytest.mark.django_db(transaction=True)
def test_rn06_entregado_y_no_entregado_a_la_vez_devuelven_el_stock_a_lo_sumo_una_vez(
    monkeypatch,
):
    e = armar_escenario()
    pedido = nuevo_pedido(e, D)

    resultados, errores = _en_paralelo(
        [lambda: cambiar(pedido, E, e.operador), lambda: cambiar(pedido, N, e.admin)],
        monkeypatch,
    )

    assert len(resultados) == 1
    assert [err.status_code for err in errores] == [409]
    pedido.refresh_from_db()
    assert HistorialEstado.objects.filter(pedido=pedido).count() == 1
    esperado = (54, 8) if pedido.estado == N else (50, 5)
    assert (stock(e.yerba), stock(e.aceite)) == esperado


@pytest.mark.django_db(transaction=True)
def test_masivos_simultaneos_con_los_mismos_pedidos_en_orden_inverso(monkeypatch):
    e = armar_escenario()
    a, b = nuevo_pedido(e), nuevo_pedido(e)

    resultados, errores = _en_paralelo(
        [
            lambda: services.cambiar_estado_masivo([a.pk, b.pk], P, e.operador),
            lambda: services.cambiar_estado_masivo([b.pk, a.pk], P, e.admin),
        ],
        monkeypatch,
    )

    # Uno cambia los dos; el otro espera, los ve ya en preparación y no cambia ninguno.
    assert len(resultados) == 1
    assert [p["id"] for p in errores[0].extra["pedidos"]] == [a.pk, b.pk]
    assert HistorialEstado.objects.count() == 2


# --- API ---------------------------------------------------------------------------------


def url_estado(pedido):
    return reverse("pedido-estado", args=[pedido.pk])


URL_MASIVO = reverse("pedido-estado-masivo")


def api_de(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


def test_api_cambia_el_estado_y_devuelve_el_detalle_con_el_historial(e):
    pedido = nuevo_pedido(e)

    response = api_de(e.operador).post(
        url_estado(pedido), {"estado": "EN_PREPARACION", "motivo": "Turno mañana"}, format="json"
    )

    assert response.status_code == 200, response.data
    assert response.data["estado"] == "EN_PREPARACION"
    (cambio,) = response.data["historial"]
    assert cambio["estado_anterior"] == "CONFIRMADO"
    assert cambio["estado_nuevo"] == "EN_PREPARACION"
    assert cambio["usuario"] == "Marta Operadora"
    assert cambio["motivo"] == "Turno mañana"


def test_api_transicion_invalida_responde_409_con_estado_actual_y_permitidos(e):
    pedido = nuevo_pedido(e, E)

    response = api_de(e.operador).post(url_estado(pedido), {"estado": "CONFIRMADO"}, format="json")

    assert response.status_code == 409
    assert response.data == {
        "codigo": "RN-10",
        "detalle": (
            f"El pedido {pedido.numero} está «Entregado»: no se puede pasar a «Confirmado». "
            "«Entregado» es un estado final."
        ),
        "estado_actual": "ENTREGADO",
        "permitidos": [],
    }


def test_api_no_entregado_devuelve_el_stock(e):
    pedido = nuevo_pedido(e, D)

    response = api_de(e.admin).post(
        url_estado(pedido), {"estado": "NO_ENTREGADO", "motivo": "Cerrado"}, format="json"
    )

    assert response.status_code == 200, response.data
    assert (stock(e.yerba), stock(e.aceite)) == (54, 8)


def test_api_cancelar_responde_400(e):
    pedido = nuevo_pedido(e)

    response = api_de(e.admin).post(url_estado(pedido), {"estado": "CANCELADO"}, format="json")

    assert response.status_code == 400
    assert response.data["codigo"] == "RN-10"


@pytest.mark.parametrize(
    ("body", "campo"),
    [
        ({}, "estado"),
        ({"estado": "PERDIDO"}, "estado"),
        ({"estado": "ENTREGADO", "motivo": "x" * 501}, "motivo"),
    ],
)
def test_api_entrada_invalida_responde_400(e, body, campo):
    pedido = nuevo_pedido(e, D)

    response = api_de(e.operador).post(url_estado(pedido), body, format="json")

    assert response.status_code == 400
    assert campo in response.data


def test_api_pedido_inexistente_responde_404(e):
    response = api_de(e.operador).post(
        reverse("pedido-estado", args=[999999]), {"estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 404


def test_api_el_cliente_recibe_403_aunque_el_pedido_sea_suyo(e):
    pedido = nuevo_pedido(e)
    cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=pedido.cliente)

    response = api_de(cliente).post(url_estado(pedido), {"estado": "EN_PREPARACION"}, format="json")

    assert response.status_code == 403
    pedido.refresh_from_db()
    assert pedido.estado == C


def test_api_masivo_cambia_todos_y_devuelve_los_resumenes(e):
    pedidos = [nuevo_pedido(e) for _ in range(2)]

    response = api_de(e.operador).post(
        URL_MASIVO, {"ids": [p.pk for p in pedidos], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 200, response.data
    assert sorted(r["id"] for r in response.data) == sorted(p.pk for p in pedidos)
    assert {r["estado"] for r in response.data} == {"EN_PREPARACION"}
    assert {r["cantidad_items"] for r in response.data} == {2}


def test_api_masivo_409_lista_los_pedidos_que_fallan(e):
    bien = nuevo_pedido(e, C)
    entregado = nuevo_pedido(e, E)

    response = api_de(e.operador).post(
        URL_MASIVO, {"ids": [bien.pk, entregado.pk], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-10"
    assert response.data["pedidos"] == [
        {
            "id": entregado.pk,
            "numero": entregado.numero,
            "estado_actual": "ENTREGADO",
            "permitidos": [],
        }
    ]
    bien.refresh_from_db()
    assert bien.estado == C


@pytest.mark.parametrize(
    ("ids", "mensaje"),
    [
        ([], "Elegí al menos un pedido."),
        (None, "Elegí al menos un pedido."),
        (list(range(1, 202)), "Podés cambiar hasta 200 pedidos a la vez."),
    ],
)
def test_api_masivo_cantidad_de_ids_invalida_responde_400(e, ids, mensaje):
    body = {"estado": "EN_PREPARACION"} if ids is None else {"ids": ids, "estado": "EN_PREPARACION"}

    response = api_de(e.operador).post(URL_MASIVO, body, format="json")

    assert response.status_code == 400
    assert response.data["ids"] == [mensaje]


def test_api_masivo_ids_repetidos_responde_400(e):
    pedido = nuevo_pedido(e)

    response = api_de(e.operador).post(
        URL_MASIVO, {"ids": [pedido.pk, pedido.pk], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 400
    assert response.data["ids"] == [f"Hay pedidos repetidos: {pedido.pk}."]


def test_api_masivo_ids_inexistentes_responde_400_y_no_cambia_ninguno(e):
    pedido = nuevo_pedido(e)

    response = api_de(e.operador).post(
        URL_MASIVO, {"ids": [pedido.pk, 999998, 999999], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 400
    assert response.data["ids"] == ["No existen los pedidos 999998, 999999."]
    pedido.refresh_from_db()
    assert pedido.estado == C


def test_api_masivo_con_200_ids_se_acepta(e):
    pedidos = [nuevo_pedido(e) for _ in range(200)]

    response = api_de(e.operador).post(
        URL_MASIVO, {"ids": [p.pk for p in pedidos], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 200, response.data
    assert HistorialEstado.objects.count() == 200


def test_api_masivo_el_cliente_recibe_403(e):
    pedido = nuevo_pedido(e)
    cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=pedido.cliente)

    response = api_de(cliente).post(
        URL_MASIVO, {"ids": [pedido.pk], "estado": "EN_PREPARACION"}, format="json"
    )

    assert response.status_code == 403
