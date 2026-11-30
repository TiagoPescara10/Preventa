"""Factories de factory-boy para los modelos de catalogo."""

import factory

from apps.catalogo.models import Categoria, Producto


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
