"""Modelos de la app catalogo: Categoria, Producto, ListaPrecios y Precio.

Los que admiten baja lógica extienden core.models.SoftDeleteModel (RN-09).
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from core.models import SoftDeleteModel, TimeStampedModel

# Tope del entero de Postgres: un valor mayor daría error de base (500) en vez de 400.
STOCK_MAXIMO = 2_147_483_647


class Categoria(SoftDeleteModel):
    """Agrupa productos (ej. "Bebidas", "Limpieza").

    - Nombre único sin distinguir mayúsculas.
    - Baja lógica (RN-09): no se puede desactivar con productos activos.
    """

    nombre = models.CharField(max_length=100)

    class Meta:
        verbose_name = "categoría"
        verbose_name_plural = "categorías"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="categoria_nombre_unico_sin_mayusculas",
                violation_error_message="Ya existe una categoría con este nombre.",
            ),
        ]

    def __str__(self):
        return self.nombre


class Producto(SoftDeleteModel):
    """Un producto que se vende por bulto (ej. "Bulto x10").

    - Código único sin distinguir mayúsculas.
    - La categoría está protegida: no se puede borrar una categoría con productos.
    - `stock_disponible` es entero y nunca negativo (la base lo exige con un CHECK).
    - Baja lógica (RN-09): un producto inactivo no aparece en el catálogo.
    """

    codigo = models.CharField("código", max_length=30)
    nombre = models.CharField(max_length=150)
    presentacion = models.CharField(
        "presentación", max_length=100, help_text='Por ejemplo "Bulto x10".'
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="productos",
        verbose_name="categoría",
    )
    stock_disponible = models.IntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(STOCK_MAXIMO)]
    )

    class Meta:
        verbose_name = "producto"
        verbose_name_plural = "productos"
        ordering = ["nombre", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower("codigo"),
                name="producto_codigo_unico_sin_mayusculas",
                violation_error_message="Ya existe un producto con este código.",
            ),
            models.CheckConstraint(
                condition=models.Q(stock_disponible__gte=0),
                name="producto_stock_no_negativo",
                violation_error_message="El stock no puede ser negativo.",
            ),
        ]

    def __str__(self):
        return f"{self.codigo} · {self.nombre}"


class ListaPrecios(SoftDeleteModel):
    """Lista de precios (ej. "Minorista", "Mayorista"). Cada cliente tiene una (RN-05).

    - Nombre único sin distinguir mayúsculas.
    - Baja lógica (RN-09): no se puede desactivar si está asignada a clientes activos.
    """

    nombre = models.CharField(max_length=100)

    class Meta:
        verbose_name = "lista de precios"
        verbose_name_plural = "listas de precios"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="lista_precios_nombre_unico_sin_mayusculas",
                violation_error_message="Ya existe una lista de precios con este nombre.",
            ),
        ]

    def __str__(self):
        return self.nombre


class Precio(TimeStampedModel):
    """Precio de un producto en una lista. Un solo precio por par (lista, producto).

    No tiene baja lógica: quitar un producto de una lista borra su precio. Los pedidos
    copian el precio unitario al confirmarse (RN-05), así que borrarlo no los altera.
    """

    lista = models.ForeignKey(
        ListaPrecios,
        on_delete=models.CASCADE,
        related_name="precios",
        verbose_name="lista de precios",
    )
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name="precios")
    precio = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "precio"
        verbose_name_plural = "precios"
        ordering = ["lista", "producto__nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["lista", "producto"],
                name="precio_unico_por_lista_y_producto",
                violation_error_message="El producto ya tiene precio en esta lista.",
            ),
            models.CheckConstraint(
                condition=models.Q(precio__gt=0),
                name="precio_mayor_a_cero",
                violation_error_message="El precio tiene que ser mayor a 0.",
            ),
        ]

    def __str__(self):
        return f"{self.producto} · {self.lista}: {self.precio}"
