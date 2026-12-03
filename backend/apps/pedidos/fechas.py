"""Fecha de entrega y horario de corte (RN-02). Funciones puras: no tocan la base.

Reglas que se aplican acá:

- Cada zona reparte ciertos días (`Zona.dias_reparto`, 0 = lunes … 5 = sábado, igual que
  `date.weekday()`) y tiene una hora de corte (`Zona.hora_corte`).
- El corte de un reparto es el día anterior a ese reparto, a la hora de corte de la zona.
- Un pedido va al próximo día de reparto cuyo corte todavía no pasó.

**Qué pasa en el instante exacto del corte.** El corte ya pasó: un pedido confirmado a
las 18:00:00 en punto, con corte 18:00, va al reparto siguiente. Llegar a tiempo es estar
*antes* del corte (`momento < corte`, intervalo semiabierto). Motivos:

1. Es lo que dice la especificación: con corte 18:00, el pedido del martes "se puede
   modificar hasta el lunes 17:59" (RN-03). La hora de corte es como el horario de cierre
   de un negocio: a las 18:00 ya está cerrado.
2. Con un límite estricto no hay ambigüedad con los segundos: 17:59:59 llega, 18:00:00 no.
3. La misma comparación sirve para RN-03 (modificar o cancelar): se puede mientras
   `momento < corte_de(fecha_entrega, zona)`.

**Zona horaria.** Todo se calcula en hora de Córdoba (`America/Argentina/Cordoba`). El
momento puede venir en cualquier zona (por ejemplo, UTC desde la base): se convierte
antes de calcular. Un momento sin zona horaria es un error de programación.

**Fuera del MVP.** Los feriados no se tienen en cuenta: un día de reparto que cae en
feriado se trata como cualquier otro.
"""

from collections.abc import Iterable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from apps.clientes.models import Zona
from core.exceptions import ConflictoError

ZONA_HORARIA = ZoneInfo("America/Argentina/Cordoba")

# El reparto más lejano posible: zona de un solo día con el corte ya pasado
# (ejemplo: reparte los lunes, corte 00:00, y el pedido es del domingo).
_DIAS_A_REVISAR = range(1, 9)


def corte_de(fecha_entrega: date, zona: Zona) -> datetime:
    """El corte del reparto de `fecha_entrega`: el día anterior a la hora de corte.

    Devuelve un datetime con zona horaria de Córdoba. Usa solo los campos de la zona
    (alcanza con una sin guardar).
    """
    return datetime.combine(fecha_entrega - timedelta(days=1), zona.hora_corte, ZONA_HORARIA)


def llega_al_corte(momento: datetime, fecha_entrega: date, zona: Zona) -> bool:
    """True si `momento` es anterior al corte de `fecha_entrega` (el instante exacto no llega)."""
    return _en_cordoba(momento) < corte_de(fecha_entrega, zona)


def calcular_fecha_entrega(zona: Zona, momento: datetime) -> date:
    """RN-02: el próximo día de reparto de la zona cuyo corte todavía no pasó.

    Lanza ConflictoError (RN-02) si la zona no tiene días de reparto: con esa zona no se
    puede pedir hasta que la distribuidora la configure.
    """
    dias = set(zona.dias_reparto or [])
    if not dias:
        raise ConflictoError(
            "RN-02",
            f"La zona {zona.nombre} no tiene días de reparto: no se pueden hacer pedidos. "
            "Comunicate con la distribuidora.",
        )
    local = _en_cordoba(momento)
    for dias_despues in _DIAS_A_REVISAR:
        candidata = local.date() + timedelta(days=dias_despues)
        if candidata.weekday() in dias and local < corte_de(candidata, zona):
            return candidata
    # Inalcanzable con días de 0 a 5 (la base lo exige): dentro de 8 días siempre hay uno.
    raise ValueError(f"Días de reparto inválidos en la zona {zona.nombre}: {zona.dias_reparto}")


def hoy_en_cordoba(momento: datetime) -> date:
    """La fecha de `momento` en hora de Córdoba (a las 23:00 de Córdoba en UTC ya es mañana)."""
    return _en_cordoba(momento).date()


def proximo_reparto(dias_reparto: Iterable[int], desde: date) -> date | None:
    """El primer día desde `desde` (incluido) que es día de reparto. None si no hay días.

    A diferencia de `calcular_fecha_entrega`, no mira el corte: sirve para saber qué reparto
    toca organizar (el panel del día), no a qué reparto llega un pedido nuevo.
    """
    dias = set(dias_reparto)
    if not dias:
        return None
    for dias_despues in range(7):
        candidata = desde + timedelta(days=dias_despues)
        if candidata.weekday() in dias:
            return candidata
    raise ValueError(f"Días de reparto inválidos: {sorted(dias)}")


def _en_cordoba(momento: datetime) -> datetime:
    if momento.tzinfo is None or momento.utcoffset() is None:
        raise ValueError("El momento tiene que tener zona horaria (por ejemplo, UTC).")
    return momento.astimezone(ZONA_HORARIA)
