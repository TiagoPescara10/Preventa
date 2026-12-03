"""Comando seed_demo y datos de demostración (issue #93)."""

from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.core.management import CommandError, call_command
from django.db.models import Count, Sum
from django.utils import timezone

from apps.catalogo.models import Categoria, ListaPrecios, Precio, Producto
from apps.clientes.models import Cliente, Zona
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos import demo
from apps.pedidos.fechas import ZONA_HORARIA, corte_de
from apps.pedidos.models import (
    TRANSICIONES,
    EstadoPedido,
    HistorialEstado,
    ModificacionPedido,
    Pedido,
)
from apps.pedidos.selectors import consolidado_de_armado, fecha_del_panel
from apps.usuarios.models import Rol, Usuario
from core.validators import normalizar_cuit

from .factories import ItemPedidoFactory, PedidoFactory

pytestmark = pytest.mark.django_db

CLAVE = "Clave-de-prueba-2026"
CUITS = [c.cuit for c in demo.COMERCIOS]


@pytest.fixture
def clave(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", CLAVE)
    return CLAVE


def seed(*args):
    call_command("seed_demo", *args, stdout=open("/dev/null", "w"))  # noqa: SIM115


def pedidos_demo():
    return Pedido.objects.filter(cliente__cuit__in=CUITS)


def conteos():
    return {
        modelo.__name__: modelo.objects.count()
        for modelo in (
            Zona,
            ListaPrecios,
            Categoria,
            Producto,
            Precio,
            Cliente,
            Usuario,
            Pedido,
            HistorialEstado,
            ModificacionPedido,
        )
    }


def verificar_reglas(ahora: datetime):
    """Lo que tiene que cumplir cualquier corrida de la demo, sea el día que sea."""
    pedidos = pedidos_demo().select_related("zona").prefetch_related("items", "historial")
    assert pedidos.count() > 50

    for pedido in pedidos:
        items = list(pedido.items.all())
        # RN-01: ningún pedido bajo el mínimo de su zona; RN-08: el total es la suma.
        assert pedido.total >= pedido.zona.monto_minimo, pedido.numero
        assert pedido.total == sum(i.subtotal for i in items)
        assert all(i.subtotal == i.precio_unitario * i.cantidad for i in items)
        assert len(items) >= 3

        # RN-10: el historial arranca en CONFIRMADO, sigue transiciones válidas y en orden
        # cronológico, sin fechas futuras, y termina en el estado actual.
        historial = sorted(pedido.historial.all(), key=lambda h: (h.fecha, h.id))
        assert historial[0].estado_anterior is None
        assert historial[0].estado_nuevo == EstadoPedido.CONFIRMADO
        for anterior, siguiente in zip(historial, historial[1:], strict=False):
            assert siguiente.estado_anterior == anterior.estado_nuevo
            assert siguiente.estado_nuevo in TRANSICIONES[anterior.estado_nuevo]
        assert historial[-1].estado_nuevo == pedido.estado
        assert all(h.fecha <= ahora for h in historial)
        # El pedido se confirmó antes del corte de su reparto (RN-02).
        assert historial[0].fecha < corte_de(pedido.fecha_entrega, pedido.zona)

    # Todos los estados, con motivo donde corresponde.
    estados = set(pedidos.values_list("estado", flat=True))
    assert estados == set(EstadoPedido.values)
    for estado in (EstadoPedido.CANCELADO, EstadoPedido.NO_ENTREGADO):
        for pedido in pedidos.filter(estado=estado):
            assert pedido.historial.get(estado_nuevo=estado).motivo.strip()
    assert ModificacionPedido.objects.filter(pedido__in=pedidos).count() >= 3

    # RN-04: un pedido activo por comercio y fecha.
    activos = pedidos.exclude(estado=EstadoPedido.CANCELADO)
    assert not activos.values("cliente", "fecha_entrega").annotate(n=Count("id")).filter(n__gt=1)

    # RN-06: el stock nunca queda negativo y hay productos sin stock.
    assert not Producto.objects.filter(stock_disponible__lt=0).exists()
    assert Producto.objects.filter(codigo__in=_codigos(), stock_disponible=0).count() >= 3

    # El panel y el consolidado del próximo reparto tienen datos de al menos dos zonas.
    fecha = fecha_del_panel(ahora)
    consolidado = consolidado_de_armado(fecha=fecha)
    assert len(consolidado.zonas) >= 2
    assert all(hoja.filas for hoja in consolidado.zonas)
    assert pedidos.filter(fecha_entrega=fecha, estado=EstadoPedido.CONFIRMADO).exists()
    # Pedidos de repartos pasados.
    assert pedidos.filter(fecha_entrega__lt=fecha - timedelta(weeks=3)).exists()


def _codigos():
    return [codigo for filas in demo.CATALOGO.values() for codigo, *_ in filas]


# --- contraseña ------------------------------------------------------------------------


def test_sin_demo_password_falla_con_un_mensaje_claro_y_no_crea_nada(monkeypatch):
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    antes = conteos()

    with pytest.raises(CommandError, match="Falta la variable de entorno DEMO_PASSWORD"):
        seed()

    assert conteos() == antes


def test_demo_password_vacia_tambien_falla(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "   ")
    with pytest.raises(CommandError, match="DEMO_PASSWORD"):
        seed()


def test_demo_password_debil_falla_con_las_validaciones_de_django(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "1234")
    with pytest.raises(CommandError, match="DEMO_PASSWORD no sirve como contraseña"):
        seed()
    assert not Usuario.objects.exists()


# --- datos ---------------------------------------------------------------------------


def test_crea_la_distribuidora_demo_y_los_datos_cumplen_las_reglas(clave):
    seed()

    verificar_reglas(timezone.now())

    # 3 zonas con días, cortes y mínimos distintos.
    zonas = Zona.objects.filter(nombre__in=[z[0] for z in demo.ZONAS])
    assert zonas.count() == 3
    for campo in ("dias_reparto", "hora_corte", "monto_minimo"):
        assert len({str(getattr(z, campo)) for z in zonas}) == 3

    # 2 listas, 6 categorías, 30 productos; alguno sin precio en una de las listas.
    minorista = ListaPrecios.objects.get(nombre=demo.MINORISTA)
    mayorista = ListaPrecios.objects.get(nombre=demo.MAYORISTA)
    assert Categoria.objects.count() == 6
    productos = Producto.objects.filter(codigo__in=_codigos())
    assert productos.count() == 30
    assert productos.exclude(precios__lista=minorista).exists()
    assert productos.exclude(precios__lista=mayorista).exists()

    # 12 comercios con CUIT válido en las tres zonas; uno inactivo, con pedidos viejos.
    comercios = Cliente.objects.filter(cuit__in=CUITS)
    assert comercios.count() == 12
    assert all(normalizar_cuit(c.cuit) == c.cuit for c in comercios)
    assert comercios.values("zona").distinct().count() == 3
    inactivo = comercios.get(activo=False)
    assert inactivo.pedidos.exists()
    assert not inactivo.pedidos.exclude(estado=EstadoPedido.ENTREGADO).exists()

    # Usuarios: un ADMIN, un OPERADOR y dos CLIENTE de comercios con listas distintas.
    usuarios = Usuario.objects.filter(email__endswith=f"@{demo.DOMINIO}")
    assert sorted(usuarios.values_list("rol", flat=True)) == sorted(
        [Rol.ADMIN, Rol.OPERADOR, Rol.CLIENTE, Rol.CLIENTE]
    )
    clientes = usuarios.filter(rol=Rol.CLIENTE).select_related("cliente")
    assert len({u.cliente.lista_precios_id for u in clientes}) == 2
    assert all(u.check_password(clave) for u in usuarios)
    # Los usuarios clientes tienen historial propio para mostrar.
    assert all(u.cliente.pedidos.count() >= 5 for u in clientes)


@pytest.mark.parametrize(
    "ahora",
    [
        # Un día de cada (domingo incluido), antes y después de los cortes (14, 16 y 18 h).
        datetime(2026, 12, 6, 23, 30, tzinfo=ZONA_HORARIA),  # domingo
        datetime(2026, 12, 7, 8, 0, tzinfo=ZONA_HORARIA),  # lunes
        datetime(2026, 12, 8, 15, 0, tzinfo=ZONA_HORARIA),  # martes
        datetime(2026, 12, 9, 17, 30, tzinfo=ZONA_HORARIA),  # miércoles
        datetime(2026, 12, 10, 23, 0, tzinfo=ZONA_HORARIA),  # jueves
        datetime(2026, 12, 11, 13, 0, tzinfo=ZONA_HORARIA),  # viernes
        datetime(2026, 12, 12, 0, 5, tzinfo=ZONA_HORARIA),  # sábado
    ],
    ids=["domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado"],
)
def test_los_datos_cumplen_las_reglas_cualquier_dia_y_hora(ahora):
    demo.sembrar(password=CLAVE, ahora=ahora)

    verificar_reglas(ahora)


def test_los_pedidos_pasan_por_los_servicios_con_numeros_correlativos(clave):
    seed()

    numeros = sorted(int(n.split("-")[1]) for n in pedidos_demo().values_list("numero", flat=True))
    assert numeros == list(range(numeros[0], numeros[0] + len(numeros)))
    # El stock reservado bajó: los productos pedidos ya no tienen el stock inicial.
    inicial = {
        codigo: stock for filas in demo.CATALOGO.values() for codigo, _, _, stock, *_ in filas
    }
    pedidos_por_codigo = dict(
        Producto.objects.filter(codigo__in=_codigos())
        .annotate(n=Count("items_pedido"))
        .values_list("codigo", "n")
    )
    for producto in Producto.objects.filter(codigo__in=_codigos()):
        if pedidos_por_codigo[producto.codigo]:
            assert producto.stock_disponible < inicial[producto.codigo]
        else:
            assert producto.stock_disponible == inicial[producto.codigo]


# --- idempotencia y --reset -----------------------------------------------------------


def test_correrlo_dos_veces_no_duplica_nada(clave):
    seed()
    antes = conteos()
    stock = dict(Producto.objects.values_list("codigo", "stock_disponible"))

    seed()

    assert conteos() == antes
    assert dict(Producto.objects.values_list("codigo", "stock_disponible")) == stock


def test_la_segunda_corrida_pone_la_contrasena_nueva(clave, monkeypatch):
    seed()
    monkeypatch.setenv("DEMO_PASSWORD", "Otra-clave-segura-99")

    seed()

    admin = Usuario.objects.get(email=f"admin@{demo.DOMINIO}")
    assert admin.check_password("Otra-clave-segura-99")


def test_no_pisa_lo_que_ya_existe(clave):
    seed()
    zona = Zona.objects.get(nombre="Zona Centro")
    zona.monto_minimo = Decimal("1000")
    zona.save()
    Precio.objects.filter(producto__codigo="AL-101").update(precio=Decimal("99"))

    seed()

    assert Zona.objects.get(pk=zona.pk).monto_minimo == Decimal("1000")
    assert set(
        Precio.objects.filter(producto__codigo="AL-101").values_list("precio", flat=True)
    ) == {Decimal("99")}


def test_reset_con_debug_false_exige_forzar(clave, settings):
    settings.DEBUG = False
    seed()
    antes = conteos()

    with pytest.raises(CommandError, match="--forzar"):
        seed("--reset")

    assert conteos() == antes


def test_reset_borra_solo_la_demo_y_la_vuelve_a_crear(clave, settings):
    settings.DEBUG = True
    # Número fuera del contador: la factory empieza en A-1001, igual que crear_pedido.
    ajeno = ItemPedidoFactory(pedido=PedidoFactory(numero="B-1", cliente=ClienteFactory())).pedido
    otra_zona = ZonaFactory(nombre="Zona Oeste")
    seed()
    antes = conteos()
    viejos = set(pedidos_demo().values_list("pk", flat=True))

    seed("--reset")

    assert conteos() == antes
    assert not viejos & set(pedidos_demo().values_list("pk", flat=True))
    assert Pedido.objects.filter(pk=ajeno.pk).exists()
    assert Zona.objects.filter(pk=otra_zona.pk).exists()


def test_reset_en_produccion_con_forzar(clave, settings):
    settings.DEBUG = False
    seed()

    seed("--reset", "--forzar")

    assert pedidos_demo().count() > 50


def test_reset_sin_demo_todavia_solo_siembra(clave, settings):
    settings.DEBUG = True
    seed("--reset")
    assert Cliente.objects.filter(cuit__in=CUITS).count() == 12


def test_reset_no_borra_nada_si_un_dato_real_usa_la_demo(clave, settings):
    settings.DEBUG = True
    seed()
    zona_demo = Zona.objects.get(nombre="Zona Norte")
    real = ClienteFactory(zona=zona_demo, nombre_fantasia="Comercio real")
    antes = conteos()

    with pytest.raises(CommandError, match="No se borró nada"):
        seed("--reset")

    assert conteos() == antes
    assert Cliente.objects.filter(pk=real.pk).exists()


def test_los_totales_de_la_demo_son_coherentes_con_los_items(clave):
    seed()
    suma = pedidos_demo().aggregate(t=Sum("total"))["t"]
    assert suma == sum(i.subtotal for p in pedidos_demo() for i in p.items.all())
