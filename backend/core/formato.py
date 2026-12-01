"""Formatos para mostrar valores en los mensajes al usuario (convención argentina)."""

from decimal import ROUND_HALF_UP, Decimal


def formatear_pesos(monto: Decimal) -> str:
    """$ con punto para los miles y coma para los centavos: Decimal("38500") -> "$ 38.500,00".

    Es el mismo formato que usa el frontend (Intl es-AR), así los mensajes coinciden.
    """
    redondeado = Decimal(monto).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    signo = "-" if redondeado < 0 else ""
    entero, centavos = f"{abs(redondeado):.2f}".split(".")
    con_miles = f"{int(entero):,}".replace(",", ".")
    return f"{signo}$ {con_miles},{centavos}"
