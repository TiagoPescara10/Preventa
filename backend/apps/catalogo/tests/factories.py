"""Factories de factory-boy para los modelos de catalogo."""

from decimal import Decimal

import factory

from apps.catalogo.models import Categoria, ListaPrecios, Precio, Producto


class CategoriaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Categoria

    nombre = factory.Sequence(lambda n: f"Categoría {n}")


class ProductoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Producto

    codigo = factory.Sequence(lambda n: f"P-{n:04d}")
    nombre = factory.Sequence(lambda n: f"Producto {n}")
    presentacion = "Bulto x10"
    categoria = factory.SubFactory(CategoriaFactory)
    stock_disponible = 50


class ListaPreciosFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ListaPrecios

    nombre = factory.Sequence(lambda n: f"Lista {n}")


class PrecioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Precio

    lista = factory.SubFactory(ListaPreciosFactory)
    producto = factory.SubFactory(ProductoFactory)
    precio = Decimal("38500.00")
