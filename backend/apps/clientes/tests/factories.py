"""Factories de factory-boy para los modelos de clientes."""

from datetime import time
from decimal import Decimal

import factory

from apps.clientes.models import DiaSemana, Zona


class ZonaFactory(factory.django.DjangoModelFactory):
    """Zona Norte de la especificación: reparte martes y viernes, corte 18:00, mínimo $150.000."""

    class Meta:
        model = Zona

    nombre = factory.Sequence(lambda n: f"Zona {n}")
    dias_reparto = factory.LazyFunction(lambda: [DiaSemana.MARTES, DiaSemana.VIERNES])
    hora_corte = time(18, 0)
    monto_minimo = Decimal("150000.00")
