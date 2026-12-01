"""Tests de services.crear_pedido (HU-09): una sección por regla, nombrados test_rnXX_...

Escenario base: Zona Norte (martes y viernes, corte 18:00, mínimo $150.000), lista
Minorista y el Almacén Doña Rosa. Yerba a $38.500 (50 bultos) y aceite a $20.000
(5 bultos). El momento por defecto es el lunes 7/12/2026 a las 10:00, así que el
reparto es el martes 8/12. Un pedido de 4 yerbas suma $154.000.
"""

import threading
from contextlib import contextmanager, suppress
from datetime import UTC, date, datetime, time
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.db import connection

from apps.catalogo.models import Precio, Producto
from apps.catalogo.tests.factories import (
    CategoriaFactory,
    ListaPreciosFactory,
    PrecioFactory,
    ProductoFactory,
)
from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos import services
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import EstadoPedido, HistorialEstado, ItemPedido, Pedido
from apps.pedidos.tests.factories import PedidoFactory
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory
from core.exceptions import ReglaDeNegocioError


def cba(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=ZONA_HORARIA)


LUNES_10 = cba(7, 10)
MARTES = date(2026, 12, 8)
VIERNES = date(2026, 12, 11)


def armar_escenario():
    zona = ZonaFactory(nombre="Zona Norte", hora_corte=time(18, 0), monto_minimo=Decimal("150000"))
    lista = ListaPreciosFactory(nombre="Minorista")
    cliente = ClienteFactory(zona=zona, lista_precios=lista, nombre_fantasia="Almacén Doña Rosa")
    usuario = UsuarioFactory(rol=Rol.CLIENTE, cliente=cliente)
    yerba = ProductoFactory(nombre="Yerba Playadito 1 kg", stock_disponible=50)
    aceite = ProductoFactory(nombre="Aceite Cocinero 1,5 L", stock_disponible=5)
    PrecioFactory(lista=lista, producto=yerba, precio=Decimal("38500.00"))
    PrecioFactory(lista=lista, producto=aceite, precio=Decimal("20000.00"))
    return SimpleNamespace(
        zona=zona, lista=lista, cliente=cliente, usuario=usuario, yerba=yerba, aceite=aceite
    )


@pytest.fixture
def e(db):
    return armar_escenario()


def item(producto, cantidad, **extra):
    return {"producto": producto.pk, "cantidad": cantidad, **extra}


def crear(e, items, *, cliente=None, momento=LUNES_10, **kwargs):
    return services.crear_pedido(
        cliente=cliente or e.cliente,
        items=items,
        creado_por=e.usuario,
        momento=momento,
        **kwargs,
    )


def otro_cliente(e, **kwargs):
    """Otro comercio de la misma zona y lista (para no chocar con la RN-04)."""
    return ClienteFactory(zona=e.zona, lista_precios=e.lista, **kwargs)


@contextmanager
def falla(codigo, status=400, item=None, contiene=""):
    """Espera un error de regla y comprueba código, status, ítem y parte del mensaje."""
    with pytest.raises(ReglaDeNegocioError) as excinfo:
        yield excinfo
    error = excinfo.value
    assert error.codigo == codigo, error.detalle
    assert error.status_code == status, error.detalle
    assert error.item == item, error.detalle
    assert contiene in error.detalle


# --- camino feliz ---------------------------------------------------------------------


def test_crear_pedido_guarda_pedido_items_historial_y_reserva_stock(e):
    pedido = crear(e, [item(e.yerba, 4), item(e.aceite, 2)], observaciones="  Tocar timbre ")

    pedido.refresh_from_db()
    assert pedido.numero == "A-1001"
    assert pedido.cliente == e.cliente
    assert pedido.zona == e.zona
    assert pedido.creado_por == e.usuario
    assert pedido.fecha_entrega == MARTES
    assert pedido.estado == EstadoPedido.CONFIRMADO
    assert pedido.total == Decimal("194000.00")
    assert pedido.observaciones == "Tocar timbre"
    assert [(i.producto, i.cantidad) for i in pedido.items.order_by("id")] == [
        (e.yerba, 4),
        (e.aceite, 2),
    ]


def test_historial_el_alta_queda_registrada_con_usuario_y_momento(e):
    pedido = crear(e, [item(e.yerba, 4)])

    alta = HistorialEstado.objects.get(pedido=pedido)
    assert alta.estado_anterior is None
    assert alta.estado_nuevo == EstadoPedido.CONFIRMADO
    assert alta.usuario == e.usuario
    assert alta.fecha == LUNES_10


def test_la_zona_queda_copiada_aunque_el_cliente_cambie_de_zona(e):
    pedido = crear(e, [item(e.yerba, 4)])

    Cliente.objects.filter(pk=e.cliente.pk).update(zona=ZonaFactory())

    pedido.refresh_from_db()
    assert pedido.zona == e.zona


# --- RN-01 · pedido mínimo por zona ---------------------------------------------------


def test_rn01_total_por_debajo_del_minimo_devuelve_400_con_el_faltante(e):
    with falla("RN-01", contiene="Faltan $ 34.500,00"):
        crear(e, [item(e.yerba, 3)])  # $115.500


def test_rn01_el_mensaje_nombra_la_zona_y_el_minimo(e):
    with falla("RN-01", contiene="El pedido mínimo de Zona Norte es $ 150.000,00."):
        crear(e, [item(e.yerba, 3)])


@pytest.mark.parametrize(
    ("minimo", "se_confirma"),
    [
        pytest.param("153999.99", True, id="un-centavo-por-debajo-del-total"),
        pytest.param("154000.00", True, id="igual-al-total"),
        pytest.param("154000.01", False, id="un-centavo-por-encima-del-total"),
        pytest.param("0.00", True, id="zona-sin-minimo"),
    ],
)
def test_rn01_total_igual_al_minimo_se_confirma(e, minimo, se_confirma):
    e.zona.monto_minimo = Decimal(minimo)
    e.zona.save()

    if se_confirma:
        assert crear(e, [item(e.yerba, 4)]).total == Decimal("154000.00")
    else:
        with falla("RN-01", contiene="Faltan $ 0,01"):
            crear(e, [item(e.yerba, 4)])


# --- RN-02 · fecha de entrega ---------------------------------------------------------


@pytest.mark.parametrize(
    ("momento", "fecha"),
    [
        pytest.param(cba(7, 17, 59), MARTES, id="un-minuto-antes-del-corte"),
        pytest.param(cba(7, 18, 0), VIERNES, id="en-el-corte"),
        pytest.param(cba(7, 18, 1), VIERNES, id="un-minuto-despues-del-corte"),
        pytest.param(
            datetime(2026, 12, 7, 20, 59, tzinfo=UTC), MARTES, id="en-utc-un-minuto-antes"
        ),
    ],
)
def test_rn02_la_fecha_de_entrega_es_el_proximo_reparto_con_corte_sin_pasar(e, momento, fecha):
    assert crear(e, [item(e.yerba, 4)], momento=momento).fecha_entrega == fecha


def test_rn02_un_pedido_tardio_no_se_rechaza_pasa_al_reparto_siguiente(e):
    pedido = crear(e, [item(e.yerba, 4)], momento=cba(10, 23, 0))  # jueves de noche

    assert pedido.fecha_entrega == date(2026, 12, 15)


# --- RN-04 · un pedido activo por cliente y fecha -------------------------------------


def test_rn04_segundo_pedido_misma_fecha_devuelve_409_con_el_numero(e):
    crear(e, [item(e.yerba, 4)])

    with falla("RN-04", status=409, contiene="Ya hay un pedido para el martes 8/12: el A-1001"):
        crear(e, [item(e.yerba, 5)], momento=cba(7, 11))


def test_rn04_si_el_primero_esta_cancelado_se_permite_uno_nuevo(e):
    primero = crear(e, [item(e.yerba, 4)])
    Pedido.objects.filter(pk=primero.pk).update(estado=EstadoPedido.CANCELADO)

    segundo = crear(e, [item(e.yerba, 4)])

    assert segundo.fecha_entrega == primero.fecha_entrega == MARTES
    assert segundo.numero == "A-1002"


def test_rn04_otra_fecha_de_entrega_se_permite(e):
    crear(e, [item(e.yerba, 4)])

    viernes = crear(e, [item(e.yerba, 4)], momento=cba(7, 18, 30))

    assert viernes.fecha_entrega == VIERNES


def test_rn04_otro_cliente_puede_pedir_para_la_misma_fecha(e):
    crear(e, [item(e.yerba, 4)])

    assert crear(e, [item(e.yerba, 4)], cliente=otro_cliente(e)).fecha_entrega == MARTES


# --- RN-05 · precios según la lista del cliente --------------------------------------


def test_rn05_el_precio_unitario_es_el_de_la_lista_del_cliente(e):
    mayorista = ListaPreciosFactory(nombre="Mayorista")
    PrecioFactory(lista=mayorista, producto=e.yerba, precio=Decimal("35000.00"))

    pedido = crear(e, [item(e.yerba, 4)])

    assert pedido.items.get().precio_unitario == Decimal("38500.00")


def test_rn05_pedir_un_producto_sin_precio_en_la_lista_devuelve_400(e):
    sin_precio = ProductoFactory(nombre="Fideos Lucchetti")
    PrecioFactory(lista=ListaPreciosFactory(), producto=sin_precio)  # precio en otra lista

    with falla("RN-05", item=sin_precio.pk, contiene="Fideos Lucchetti no tiene precio"):
        crear(e, [item(e.yerba, 4), item(sin_precio, 1)])


def test_rn05_un_cambio_de_precio_no_altera_pedidos_confirmados(e):
    pedido = crear(e, [item(e.yerba, 4)])

    Precio.objects.filter(lista=e.lista, producto=e.yerba).update(precio=Decimal("41000.00"))

    renglon = pedido.items.get()
    renglon.refresh_from_db()
    pedido.refresh_from_db()
    assert renglon.precio_unitario == Decimal("38500.00")
    assert pedido.total == Decimal("154000.00")


# --- RN-06 · stock disponible y reserva -----------------------------------------------


def test_rn06_confirmar_descuenta_el_stock(e):
    crear(e, [item(e.yerba, 4), item(e.aceite, 3)])

    e.yerba.refresh_from_db()
    e.aceite.refresh_from_db()
    assert (e.yerba.stock_disponible, e.aceite.stock_disponible) == (46, 2)


def test_rn06_ejemplo_de_la_especificacion_hay_5_uno_pide_3_y_otro_3_se_rechaza(e):
    crear(e, [item(e.yerba, 4), item(e.aceite, 3)])

    with falla(
        "RN-06", item=e.aceite.pk, contiene="Solo podés pedir hasta 2 bultos de Aceite Cocinero"
    ):
        crear(e, [item(e.yerba, 4), item(e.aceite, 3)], cliente=otro_cliente(e))


@pytest.mark.parametrize(
    ("stock", "mensaje"),
    [
        pytest.param(1, "Solo podés pedir hasta 1 bulto de Aceite Cocinero 1,5 L.", id="queda-1"),
        pytest.param(
            0, "Aceite Cocinero 1,5 L se quedó sin stock: sacalo del pedido.", id="sin-stock"
        ),
    ],
)
def test_rn06_el_mensaje_dice_cuanto_se_puede_pedir(e, stock, mensaje):
    Producto.objects.filter(pk=e.aceite.pk).update(stock_disponible=stock)

    with falla("RN-06", item=e.aceite.pk) as error:
        crear(e, [item(e.yerba, 4), item(e.aceite, 2)])

    assert error.value.detalle == mensaje


def test_rn06_pedir_justo_todo_el_stock_se_permite_y_lo_deja_en_cero(e):
    crear(e, [item(e.yerba, 4), item(e.aceite, 5)])

    e.aceite.refresh_from_db()
    assert e.aceite.stock_disponible == 0


def test_rn06_pedir_uno_mas_que_el_stock_devuelve_400(e):
    with falla("RN-06", item=e.aceite.pk, contiene="hasta 5 bultos"):
        crear(e, [item(e.yerba, 4), item(e.aceite, 6)])


# --- RN-07 · cantidades e ítems válidos -----------------------------------------------


@pytest.mark.parametrize(
    "cantidad",
    [
        pytest.param(0, id="cero"),
        pytest.param(-1, id="negativa"),
        pytest.param(2.5, id="decimal"),
        pytest.param(2.0, id="decimal-entero"),
        pytest.param(1000, id="mayor-a-999"),
        pytest.param("3", id="texto"),
        pytest.param(True, id="booleano"),
        pytest.param(None, id="nula"),
    ],
)
def test_rn07_cantidad_invalida_devuelve_400_con_el_id_del_producto(e, cantidad):
    with falla(
        "RN-07", item=e.aceite.pk, contiene="La cantidad de Aceite Cocinero 1,5 L tiene que ser"
    ):
        crear(e, [item(e.yerba, 4), item(e.aceite, cantidad)])


@pytest.mark.parametrize("cantidad", [1, 999])
def test_rn07_cantidades_en_los_bordes_se_aceptan(e, cantidad):
    Producto.objects.filter(pk=e.aceite.pk).update(stock_disponible=999)
    e.zona.monto_minimo = Decimal("0")
    e.zona.save()

    pedido = crear(e, [item(e.aceite, cantidad)])

    assert pedido.items.get().cantidad == cantidad


def test_rn07_producto_repetido_devuelve_400_con_el_id_del_producto(e):
    with falla("RN-07", item=e.yerba.pk, contiene="Yerba Playadito 1 kg está repetido"):
        crear(e, [item(e.yerba, 2), item(e.aceite, 1), item(e.yerba, 2)])


def test_rn07_pedido_sin_items_devuelve_400(e):
    with falla("RN-07", contiene="al menos un producto"):
        crear(e, [])


# --- RN-08 · total calculado en el servidor -------------------------------------------


def test_rn08_subtotal_es_cantidad_por_precio_y_total_la_suma(e):
    pedido = crear(e, [item(e.yerba, 4), item(e.aceite, 3)])

    subtotales = {i.producto_id: i.subtotal for i in pedido.items.all()}
    assert subtotales == {e.yerba.pk: Decimal("154000.00"), e.aceite.pk: Decimal("60000.00")}
    assert pedido.total == Decimal("214000.00")


def test_rn08_precios_subtotales_y_total_enviados_se_ignoran(e):
    adulterado = item(e.yerba, 4, precio_unitario="1.00", subtotal="4.00", total="4.00")

    pedido = crear(e, [adulterado])

    renglon = pedido.items.get()
    assert renglon.precio_unitario == Decimal("38500.00")
    assert renglon.subtotal == Decimal("154000.00")
    assert pedido.total == Decimal("154000.00")


# --- RN-09 · baja lógica --------------------------------------------------------------


def test_rn09_un_cliente_inactivo_recibe_403(e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)

    with falla("RN-09", status=403, contiene="Almacén Doña Rosa está inactivo"):
        crear(e, [item(e.yerba, 4)])


def test_rn09_un_cliente_con_la_lista_inactiva_recibe_403(e):
    e.lista.desactivar()

    with falla("RN-09", status=403, contiene="lista de precios de Almacén Doña Rosa"):
        crear(e, [item(e.yerba, 4)])


def test_rn09_pedir_un_producto_inactivo_devuelve_400_en_ese_item(e):
    e.aceite.desactivar()

    with falla("RN-09", item=e.aceite.pk, contiene="Aceite Cocinero 1,5 L ya no está disponible"):
        crear(e, [item(e.yerba, 4), item(e.aceite, 1)])


def test_rn09_pedir_un_producto_de_categoria_inactiva_devuelve_400(e):
    categoria = CategoriaFactory(activo=False)
    Producto.objects.filter(pk=e.aceite.pk).update(categoria=categoria)

    with falla("RN-09", item=e.aceite.pk, contiene="ya no está disponible"):
        crear(e, [item(e.yerba, 4), item(e.aceite, 1)])


def test_rn09_pedir_un_producto_que_no_existe_devuelve_400(e):
    with falla("RN-09", item=999_999, contiene="no existe"):
        crear(e, [item(e.yerba, 4), {"producto": 999_999, "cantidad": 1}])


# --- RN-14 · numeración ---------------------------------------------------------------


def test_rn14_dos_pedidos_seguidos_tienen_numeros_consecutivos(e):
    primero = crear(e, [item(e.yerba, 4)])
    segundo = crear(e, [item(e.yerba, 4)], cliente=otro_cliente(e))

    assert (primero.numero, segundo.numero) == ("A-1001", "A-1002")


# --- orden de las reglas --------------------------------------------------------------


@pytest.mark.parametrize(
    ("preparar", "items", "codigo"),
    [
        pytest.param(
            lambda e: Cliente.objects.filter(pk=e.cliente.pk).update(activo=False),
            lambda e: [],
            "RN-09",
            id="cliente-inactivo-antes-que-items-vacios",
        ),
        pytest.param(
            lambda e: e.aceite.desactivar(),
            lambda e: [item(e.aceite, 0)],
            "RN-09",
            id="producto-inactivo-antes-que-cantidad",
        ),
        pytest.param(
            lambda e: crear(e, [item(e.yerba, 4)]),
            lambda e: [item(e.yerba, 0)],
            "RN-07",
            id="cantidad-antes-que-pedido-duplicado",
        ),
        pytest.param(
            lambda e: crear(e, [item(e.yerba, 4)]),
            lambda e: [item(e.aceite, 6)],
            "RN-04",
            id="pedido-duplicado-antes-que-stock",
        ),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.aceite, 6)],
            "RN-06",
            id="stock-antes-que-minimo",
        ),
    ],
)
def test_las_reglas_se_aplican_en_el_orden_definido(e, preparar, items, codigo):
    preparar(e)

    with pytest.raises(ReglaDeNegocioError) as error:
        crear(e, items(e))

    assert error.value.codigo == codigo


# --- atomicidad: ante cualquier error no queda nada -----------------------------------


def _desactivar_cliente(e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)


def _pedido_previo_misma_fecha(e):
    """Un pedido para el martes, creado a mano para que no consuma el contador."""
    PedidoFactory(cliente=e.cliente, zona=e.zona, numero="B-1", fecha_entrega=MARTES)


@pytest.mark.parametrize(
    ("preparar", "items", "codigo"),
    [
        pytest.param(
            _desactivar_cliente, lambda e: [item(e.yerba, 4)], "RN-09", id="RN-09-cliente"
        ),
        pytest.param(
            lambda e: e.aceite.desactivar(),
            lambda e: [item(e.yerba, 4), item(e.aceite, 1)],
            "RN-09",
            id="RN-09-producto",
        ),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.yerba, 4), item(ProductoFactory(), 1)],
            "RN-05",
            id="RN-05-sin-precio",
        ),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.yerba, 4), item(e.yerba, 1)],
            "RN-07",
            id="RN-07-repetido",
        ),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.yerba, 4), item(e.aceite, 0)],
            "RN-07",
            id="RN-07-cantidad",
        ),
        pytest.param(_pedido_previo_misma_fecha, lambda e: [item(e.yerba, 4)], "RN-04", id="RN-04"),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.yerba, 4), item(e.aceite, 6)],
            "RN-06",
            id="RN-06-ultimo-item",
        ),
        pytest.param(
            lambda e: None,
            lambda e: [item(e.aceite, 6), item(e.yerba, 4)],
            "RN-06",
            id="RN-06-primer-item",
        ),
        pytest.param(
            lambda e: None, lambda e: [item(e.yerba, 3), item(e.aceite, 1)], "RN-01", id="RN-01"
        ),
    ],
)
def test_ante_cualquier_error_no_queda_nada_guardado_ni_stock_tocado(e, preparar, items, codigo):
    preparar(e)
    pedidos_antes = Pedido.objects.count()

    with pytest.raises(ReglaDeNegocioError) as error:
        crear(e, items(e))

    assert error.value.codigo == codigo
    assert Pedido.objects.count() == pedidos_antes
    assert not ItemPedido.objects.exists()
    assert not HistorialEstado.objects.exists()
    e.yerba.refresh_from_db()
    e.aceite.refresh_from_db()
    assert (e.yerba.stock_disponible, e.aceite.stock_disponible) == (50, 5)
    # El número no se consumió: el próximo pedido válido es el A-1001.
    assert crear(e, [item(e.yerba, 4)], cliente=otro_cliente(e)).numero == "A-1001"


def test_un_error_al_guardar_revierte_todo_incluido_el_numero_y_el_stock(e, monkeypatch):
    """Si algo falla después de reservar (acá, el historial), la transacción vuelve atrás."""

    def explota(*args, **kwargs):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(HistorialEstado.objects, "create", explota)

    with pytest.raises(RuntimeError):
        crear(e, [item(e.yerba, 4)])

    monkeypatch.undo()
    assert not Pedido.objects.exists()
    assert not ItemPedido.objects.exists()
    e.yerba.refresh_from_db()
    assert e.yerba.stock_disponible == 50
    assert crear(e, [item(e.yerba, 4)]).numero == "A-1001"


# --- concurrencia ---------------------------------------------------------------------


def _en_paralelo(tareas, monkeypatch):
    """Corre las tareas a la vez y devuelve (resultados, errores de regla).

    Fuerza la carrera con una barrera en el cálculo de la fecha, que pasa después de leer
    el cliente y el stock y antes de reservar:

    - Sin los bloqueos, todas las transacciones llegan a la barrera con el mismo stock
      leído y siguen juntas: la carrera ocurre siempre, sin depender de la carga de la
      máquina (una demora fija fallaba si un hilo arrancaba tarde).
    - Con los bloqueos, solo llega la que tiene el bloqueo (las demás esperan antes); al
      vencer el tiempo límite la barrera se rompe y cada una sigue sin esperar.
    """
    original = services.calcular_fecha_entrega
    punto_de_carrera = threading.Barrier(len(tareas), timeout=2)

    def en_carrera(*args, **kwargs):
        with suppress(threading.BrokenBarrierError):
            punto_de_carrera.wait()
        return original(*args, **kwargs)

    monkeypatch.setattr(services, "calcular_fecha_entrega", en_carrera)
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
def test_rn06_dos_pedidos_simultaneos_por_las_ultimas_unidades(monkeypatch):
    e = armar_escenario()
    e.zona.monto_minimo = Decimal("0")
    e.zona.save()
    rival = otro_cliente(e)

    resultados, errores = _en_paralelo(
        [
            lambda: crear(e, [item(e.aceite, 3)]),
            lambda: crear(e, [item(e.aceite, 3)], cliente=rival),
        ],
        monkeypatch,
    )

    assert len(resultados) == 1
    assert [(err.codigo, err.detalle) for err in errores] == [
        ("RN-06", "Solo podés pedir hasta 2 bultos de Aceite Cocinero 1,5 L.")
    ]
    e.aceite.refresh_from_db()
    assert e.aceite.stock_disponible == 2
    assert sum(ItemPedido.objects.values_list("cantidad", flat=True)) == 3


@pytest.mark.django_db(transaction=True)
def test_rn06_muchos_pedidos_simultaneos_nunca_dejan_el_stock_negativo(monkeypatch):
    e = armar_escenario()
    e.zona.monto_minimo = Decimal("0")
    e.zona.save()
    clientes = [otro_cliente(e) for _ in range(4)]

    resultados, errores = _en_paralelo(
        [lambda c=c: crear(e, [item(e.aceite, 2)], cliente=c) for c in clientes],
        monkeypatch,
    )

    # 5 bultos alcanzan para dos pedidos de 2; los otros dos se rechazan.
    assert len(resultados) == 2
    assert {err.codigo for err in errores} == {"RN-06"}
    e.aceite.refresh_from_db()
    assert e.aceite.stock_disponible == 1
    assert sorted(p.numero for p in resultados) == ["A-1001", "A-1002"]


@pytest.mark.django_db(transaction=True)
def test_rn04_dos_pedidos_simultaneos_del_mismo_cliente_y_fecha(monkeypatch):
    e = armar_escenario()
    e.zona.monto_minimo = Decimal("0")
    e.zona.save()

    # Productos distintos a propósito: así no los pone en fila el bloqueo de un producto
    # compartido y la RN-04 depende solo del bloqueo del cliente.
    resultados, errores = _en_paralelo(
        [lambda: crear(e, [item(e.yerba, 4)]), lambda: crear(e, [item(e.aceite, 3)])],
        monkeypatch,
    )

    assert len(resultados) == 1
    assert [(err.codigo, err.status_code) for err in errores] == [("RN-04", 409)]
    assert Pedido.objects.count() == 1
    e.yerba.refresh_from_db()
    e.aceite.refresh_from_db()
    reservado = {i.producto_id: i.cantidad for i in resultados[0].items.all()}
    assert e.yerba.stock_disponible == 50 - reservado.get(e.yerba.pk, 0)
    assert e.aceite.stock_disponible == 5 - reservado.get(e.aceite.pk, 0)
