"""Factories de factory-boy para los modelos de clientes."""

from datetime import time
from decimal import Decimal

import factory

from apps.catalogo.tests.factories import ListaPreciosFactory
from apps.clientes.models import Cliente, DiaSemana, Zona
from core.validators import digito_verificador_cuit


class ZonaFactory(factory.django.DjangoModelFactory):
    """Zona Norte de la especificación: reparte martes y viernes, corte 18:00, mínimo $150.000."""

    class Meta:
        model = Zona

    nombre = factory.Sequence(lambda n: f"Zona {n}")
    dias_reparto = factory.LazyFunction(lambda: [DiaSemana.MARTES, DiaSemana.VIERNES])
    hora_corte = time(18, 0)
    monto_minimo = Decimal("150000.00")


def cuit_valido(n: int, prefijo: str = "30") -> str:
    """El n-ésimo CUIT válido (con dígito verificador correcto) del prefijo dado."""
    numero = 10_000_000 + n
    while True:
        verificador = digito_verificador_cuit(f"{prefijo}{numero:08d}")
        if verificador is not None:
            return f"{prefijo}-{numero:08d}-{verificador}"
        numero += 50_000_000  # salta los números sin dígito válido sin chocar con otros n


class ClienteFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Cliente

    razon_social = factory.Sequence(lambda n: f"Almacén {n} S.R.L.")
    nombre_fantasia = factory.Sequence(lambda n: f"Almacén {n}")
    cuit = factory.Sequence(cuit_valido)
    direccion = factory.Sequence(lambda n: f"San Martín {100 + n}")
    localidad = "Villa María"
    telefono = "0353 452-1234"
    zona = factory.SubFactory(ZonaFactory)
    lista_precios = factory.SubFactory(ListaPreciosFactory)
