from decimal import Decimal

import pytest

from core.formato import formatear_pesos


@pytest.mark.parametrize(
    ("monto", "esperado"),
    [
        (Decimal("0"), "$ 0,00"),
        (Decimal("1"), "$ 1,00"),
        (Decimal("999.5"), "$ 999,50"),
        (Decimal("1000"), "$ 1.000,00"),
        (Decimal("38500"), "$ 38.500,00"),
        (Decimal("150000.00"), "$ 150.000,00"),
        (Decimal("1250000.05"), "$ 1.250.000,05"),
        (Decimal("0.005"), "$ 0,01"),
        (Decimal("-1500"), "-$ 1.500,00"),
    ],
)
def test_formatear_pesos_con_la_convencion_argentina(monto, esperado):
    assert formatear_pesos(monto) == esperado
