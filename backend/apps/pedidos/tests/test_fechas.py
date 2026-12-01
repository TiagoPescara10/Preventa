"""Tests de fecha de entrega y horario de corte (RN-02), sobre apps/pedidos/fechas.py.

Son funciones puras: las zonas se crean sin guardar y no se usa la base.

Semana de referencia (diciembre de 2026, hora de Córdoba, UTC-3):
    lun 7 · mar 8 · mié 9 · jue 10 · vie 11 · sáb 12 · dom 13 · lun 14 · mar 15 …

PARTICIONES DE EQUIVALENCIA
1. Momento respecto del corte del próximo reparto:
   a) antes del corte → ese reparto
   b) en el corte o después → el reparto siguiente
   Decisión: el instante exacto del corte ya no llega (ver el docstring de fechas.py).
2. Día de la semana del momento:
   a) día sin reparto, antes de un día de reparto (lunes antes del martes)
   b) día de reparto (martes): nunca se entrega el mismo día
   c) sábado y d) domingo: cruce de semana
   e) domingo como día de corte (zona que reparte los lunes)
3. Cantidad de días de reparto de la zona: uno · varios (martes y viernes) · todos
   (lunes a sábado).
4. Hora de corte: el mínimo 00:00 · una típica 18:00 · el máximo 23:59.
5. Zona horaria del momento: Córdoba · UTC del mismo día · UTC que en Córdoba todavía es
   el día anterior.
6. Entradas inválidas: zona sin días de reparto (409 RN-02) · momento sin zona horaria.

VALORES LÍMITE
- Alrededor de cada corte: 1 minuto antes, el instante exacto, 1 minuto después, y el
  último microsegundo antes.
- Corte 00:00: el corte cae en el borde del día (23:59 del día anterior llega).
- Corte 23:59: el último minuto del día (23:58 llega, 23:59 y 23:59:59 no).
- Mayor distancia posible: zona de un solo día con el corte recién pasado (8 días).

PROPIEDADES (todos los minutos de una semana, para varias zonas)
- La fecha calculada es un día de reparto de la zona.
- Su corte es posterior al momento.
- Es la más cercana: ningún día de reparto anterior tiene el corte sin pasar.
- Nunca es el mismo día del pedido.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from apps.clientes.models import DiaSemana, Zona
from apps.pedidos.fechas import ZONA_HORARIA, calcular_fecha_entrega, corte_de, llega_al_corte
from core.exceptions import ConflictoError

LUN, MAR, MIE, JUE, VIE, SAB = (
    DiaSemana.LUNES,
    DiaSemana.MARTES,
    DiaSemana.MIERCOLES,
    DiaSemana.JUEVES,
    DiaSemana.VIERNES,
    DiaSemana.SABADO,
)
TODOS_LOS_DIAS = [LUN, MAR, MIE, JUE, VIE, SAB]


def zona(dias, hora_corte=time(18, 0), nombre="Zona de prueba"):
    """Una zona sin guardar: las funciones son puras y no tocan la base."""
    return Zona(nombre=nombre, dias_reparto=dias, hora_corte=hora_corte)


def cba(dia, hora, minuto=0, segundo=0, microsegundo=0):
    """Un momento de diciembre de 2026 en hora de Córdoba."""
    return datetime(2026, 12, dia, hora, minuto, segundo, microsegundo, tzinfo=ZONA_HORARIA)


def utc(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=UTC)


def dic(dia):
    return date(2026, 12, dia)


NORTE = zona([MAR, VIE], time(18, 0), "Zona Norte")  # la de los ejemplos de la especificación


# --- corte_de -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fecha_entrega", "hora_corte", "esperado"),
    [
        pytest.param(dic(8), time(18, 0), cba(7, 18), id="martes-corte-el-lunes-18"),
        pytest.param(dic(14), time(18, 0), cba(13, 18), id="lunes-corte-el-domingo"),
        pytest.param(dic(8), time(0, 0), cba(7, 0), id="corte-00:00-empieza-el-dia-anterior"),
        pytest.param(dic(8), time(23, 59), cba(7, 23, 59), id="corte-23:59"),
        pytest.param(
            date(2027, 1, 1),
            time(18, 0),
            datetime(2026, 12, 31, 18, tzinfo=ZONA_HORARIA),
            id="cruce-de-año",
        ),
    ],
)
def test_rn02_el_corte_es_el_dia_anterior_a_la_hora_de_corte(fecha_entrega, hora_corte, esperado):
    corte = corte_de(fecha_entrega, zona([MAR], hora_corte))

    assert corte == esperado
    assert corte.tzinfo == ZONA_HORARIA


def test_rn02_el_corte_en_utc_es_tres_horas_despues():
    assert corte_de(dic(8), NORTE).astimezone(UTC) == utc(7, 21)


@pytest.mark.parametrize(
    ("momento", "llega"),
    [
        pytest.param(cba(7, 17, 59), True, id="un-minuto-antes"),
        pytest.param(cba(7, 17, 59, 59, 999_999), True, id="ultimo-microsegundo-antes"),
        pytest.param(cba(7, 18, 0), False, id="exacto"),
        pytest.param(cba(7, 18, 1), False, id="un-minuto-despues"),
        pytest.param(utc(7, 20, 59), True, id="utc-un-minuto-antes"),
        pytest.param(utc(7, 21, 0), False, id="utc-exacto"),
    ],
)
def test_rn02_llega_al_corte_solo_si_es_anterior(momento, llega):
    assert llega_al_corte(momento, dic(8), NORTE) is llega


# --- calcular_fecha_entrega: casos de la especificación y límites del corte ---------


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        # Partición 1 con límites, ejemplo de la especificación (lunes 17:59 / 18:01).
        pytest.param(cba(7, 17, 59), dic(8), id="lun-17:59-un-minuto-antes-sale-martes"),
        pytest.param(cba(7, 17, 59, 59, 999_999), dic(8), id="lun-ultimo-microsegundo-sale-martes"),
        pytest.param(cba(7, 18, 0), dic(11), id="lun-18:00-exacto-sale-viernes"),
        pytest.param(cba(7, 18, 1), dic(11), id="lun-18:01-un-minuto-despues-sale-viernes"),
        # Lo mismo con el corte del viernes (jueves 18:00): el siguiente cruza de semana.
        pytest.param(cba(10, 17, 59), dic(11), id="jue-17:59-sale-viernes"),
        pytest.param(cba(10, 18, 0), dic(15), id="jue-18:00-sale-martes-siguiente"),
        # Partición 2: día de reparto, sábado y domingo.
        pytest.param(cba(8, 9, 0), dic(11), id="martes-no-sale-el-mismo-dia"),
        pytest.param(cba(7, 0, 0), dic(8), id="lun-00:00-sale-martes"),
        pytest.param(cba(12, 10, 0), dic(15), id="sabado-cruza-de-semana"),
        pytest.param(cba(13, 23, 59), dic(15), id="domingo-cruza-de-semana"),
    ],
)
def test_rn02_zona_norte_martes_y_viernes_corte_18(momento, esperada):
    assert calcular_fecha_entrega(NORTE, momento) == esperada


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        pytest.param(cba(12, 10, 0), dic(14), id="sabado-sale-lunes"),
        pytest.param(cba(13, 17, 59), dic(14), id="domingo-17:59-sale-lunes"),
        pytest.param(cba(13, 18, 0), dic(17), id="domingo-18:00-exacto-sale-jueves"),
        pytest.param(cba(13, 18, 1), dic(17), id="domingo-18:01-sale-jueves"),
    ],
)
def test_rn02_reparto_el_lunes_tiene_el_corte_el_domingo(momento, esperada):
    assert calcular_fecha_entrega(zona([LUN, JUE]), momento) == esperada


# --- partición 3: cantidad de días de reparto -----------------------------------------


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        pytest.param(cba(8, 17, 59), dic(9), id="un-minuto-antes-sale-esta-semana"),
        pytest.param(cba(8, 18, 0), dic(16), id="exacto-espera-una-semana"),
        pytest.param(cba(9, 10, 0), dic(16), id="el-mismo-miercoles-sale-el-siguiente"),
        pytest.param(cba(13, 12, 0), dic(16), id="domingo"),
    ],
)
def test_rn02_zona_que_reparte_un_solo_dia(momento, esperada):
    assert calcular_fecha_entrega(zona([MIE]), momento) == esperada


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        pytest.param(cba(7, 17, 59), dic(8), id="lun-antes-sale-martes"),
        pytest.param(cba(7, 18, 0), dic(9), id="lun-exacto-sale-miercoles"),
        pytest.param(cba(11, 17, 59), dic(12), id="vie-antes-sale-sabado"),
        pytest.param(cba(11, 18, 0), dic(14), id="vie-exacto-salta-el-domingo"),
        pytest.param(cba(12, 10, 0), dic(14), id="sabado-sale-lunes"),
        pytest.param(cba(13, 17, 59), dic(14), id="domingo-antes-sale-lunes"),
        pytest.param(cba(13, 18, 0), dic(15), id="domingo-exacto-sale-martes"),
    ],
)
def test_rn02_zona_que_reparte_todos_los_dias(momento, esperada):
    assert calcular_fecha_entrega(zona(TODOS_LOS_DIAS), momento) == esperada


# --- partición 4: hora de corte en los extremos ---------------------------------------


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        pytest.param(cba(6, 23, 59), dic(8), id="dom-23:59-llega-al-martes"),
        pytest.param(cba(7, 0, 0), dic(11), id="lun-00:00-exacto-sale-viernes"),
        pytest.param(cba(7, 0, 1), dic(11), id="lun-00:01-sale-viernes"),
    ],
)
def test_rn02_corte_a_las_00_00(momento, esperada):
    assert calcular_fecha_entrega(zona([MAR, VIE], time(0, 0)), momento) == esperada


@pytest.mark.parametrize(
    ("momento", "esperada"),
    [
        pytest.param(cba(7, 23, 58), dic(8), id="lun-23:58-sale-martes"),
        pytest.param(cba(7, 23, 59), dic(11), id="lun-23:59-exacto-sale-viernes"),
        pytest.param(cba(7, 23, 59, 59), dic(11), id="lun-23:59:59-sale-viernes"),
        pytest.param(cba(8, 0, 0), dic(11), id="mar-00:00-sale-viernes"),
    ],
)
def test_rn02_corte_a_las_23_59(momento, esperada):
    assert calcular_fecha_entrega(zona([MAR, VIE], time(23, 59)), momento) == esperada


def test_rn02_la_mayor_distancia_es_de_ocho_dias():
    # Reparte solo los lunes, corte 00:00: el domingo a las 00:00 ya pasó el corte del lunes.
    solo_lunes = zona([LUN], time(0, 0))

    assert calcular_fecha_entrega(solo_lunes, cba(12, 23, 59)) == dic(14)
    assert calcular_fecha_entrega(solo_lunes, cba(13, 0, 0)) == dic(21)


# --- partición 5: zona horaria del momento ---------------------------------------------


@pytest.mark.parametrize(
    ("zona_de_prueba", "momento", "esperada"),
    [
        # 20:59 UTC = 17:59 en Córdoba (mismo día en las dos zonas).
        pytest.param(NORTE, utc(7, 20, 59), dic(8), id="utc-un-minuto-antes"),
        pytest.param(NORTE, utc(7, 21, 0), dic(11), id="utc-exacto"),
        # 02:30 UTC del martes = 23:30 del lunes en Córdoba: todavía llega al martes.
        # Si se usara la fecha UTC (martes), saldría el viernes.
        pytest.param(
            zona([MAR, VIE], time(23, 59)),
            utc(8, 2, 30),
            dic(8),
            id="utc-martes-es-lunes-en-cordoba",
        ),
        # 01:00 UTC del domingo = 22:00 del sábado: con reparto el lunes y corte 00:00, llega.
        pytest.param(
            zona([LUN], time(0, 0)), utc(13, 1, 0), dic(14), id="utc-domingo-es-sabado-en-cordoba"
        ),
        # Otra zona horaria cualquiera también se convierte (Madrid, UTC+1 en diciembre).
        pytest.param(
            NORTE,
            datetime(2026, 12, 7, 21, 59, tzinfo=ZoneInfo("Europe/Madrid")),
            dic(8),
            id="otra-zona-horaria",
        ),
    ],
)
def test_rn02_el_momento_se_convierte_a_hora_de_cordoba(zona_de_prueba, momento, esperada):
    assert calcular_fecha_entrega(zona_de_prueba, momento) == esperada


# --- partición 6: entradas inválidas --------------------------------------------------


@pytest.mark.parametrize("dias", [[], None], ids=["lista-vacia", "nulo"])
def test_rn02_zona_sin_dias_de_reparto_no_permite_pedir(dias):
    with pytest.raises(ConflictoError) as error:
        calcular_fecha_entrega(zona(dias, nombre="Zona Sur"), cba(7, 10))

    assert error.value.codigo == "RN-02"
    assert error.value.status_code == 409
    assert "Zona Sur no tiene días de reparto" in error.value.detalle


def test_un_momento_sin_zona_horaria_es_un_error_de_programacion():
    with pytest.raises(ValueError, match="zona horaria"):
        calcular_fecha_entrega(NORTE, datetime(2026, 12, 7, 17, 59))


# --- propiedades: todos los minutos de una semana -------------------------------------

ZONAS_PARA_PROPIEDADES = [
    pytest.param(NORTE, id="martes-y-viernes-18:00"),
    pytest.param(zona([LUN, JUE], time(18, 0)), id="lunes-y-jueves-18:00"),
    pytest.param(zona([MIE], time(12, 30)), id="solo-miercoles-12:30"),
    pytest.param(zona([LUN], time(0, 0)), id="solo-lunes-00:00"),
    pytest.param(zona([SAB], time(23, 59)), id="solo-sabado-23:59"),
    pytest.param(zona(TODOS_LOS_DIAS, time(18, 0)), id="todos-los-dias-18:00"),
]


def minutos_de_una_semana():
    """Todos los minutos desde el lunes 7 a las 00:00 hasta el domingo 13 a las 23:59."""
    inicio = cba(7, 0, 0)
    return (inicio + timedelta(minutes=m) for m in range(7 * 24 * 60))


@pytest.mark.parametrize("zona_de_prueba", ZONAS_PARA_PROPIEDADES)
def test_rn02_propiedades_para_cualquier_momento_de_la_semana(zona_de_prueba):
    dias = set(zona_de_prueba.dias_reparto)

    for momento in minutos_de_una_semana():
        # Se alterna Córdoba y UTC para que la conversión también quede cubierta.
        entrada = momento.astimezone(UTC) if momento.minute % 2 else momento
        fecha = calcular_fecha_entrega(zona_de_prueba, entrada)

        assert fecha.weekday() in dias, momento
        assert corte_de(fecha, zona_de_prueba) > momento, momento
        assert fecha > momento.date(), momento
        # Es la más cercana: los días de reparto anteriores ya tienen el corte pasado.
        dia = momento.date() + timedelta(days=1)
        while dia < fecha:
            assert dia.weekday() not in dias or corte_de(dia, zona_de_prueba) <= momento, (
                momento,
                dia,
            )
            dia += timedelta(days=1)
