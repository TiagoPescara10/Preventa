"""Factories de factory-boy para los modelos de pedidos.

Crean filas directo en la base, sin pasar por services.py: sirven para preparar datos
y para probar las restricciones de los modelos, no las reglas.
"""

from datetime import date
from decimal import Decimal

import factory

from apps.catalogo.tests.factories import ProductoFactory
from apps.clientes.tests.factories import ClienteFactory
from apps.pedidos.models import EstadoPedido, HistorialEstado, ItemPedido, Pedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory


class PedidoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Pedido

    numero = factory.Sequence(lambda n: f"A-{1001 + n}")
    cliente = factory.SubFactory(ClienteFactory)
    zona = factory.SelfAttribute("cliente.zona")
    creado_por = factory.SubFactory(UsuarioFactory, rol=Rol.OPERADOR)
    fecha_entrega = date(2026, 12, 8)
    estado = EstadoPedido.CONFIRMADO
    total = Decimal("0.00")


class ItemPedidoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ItemPedido

    pedido = factory.SubFactory(PedidoFactory)
    producto = factory.SubFactory(ProductoFactory)
    cantidad = 2
    precio_unitario = Decimal("38500.00")
    subtotal = factory.LazyAttribute(lambda o: o.cantidad * o.precio_unitario)


class HistorialEstadoFactory(factory.django.DjangoModelFactory):
    """Por defecto, el alta: sin estado anterior y CONFIRMADO."""

    class Meta:
        model = HistorialEstado

    pedido = factory.SubFactory(PedidoFactory)
    estado_anterior = None
    estado_nuevo = EstadoPedido.CONFIRMADO
    usuario = factory.SelfAttribute("pedido.creado_por")
