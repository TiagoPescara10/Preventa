"""Modelos de la app catalogo: Categoria y Producto.

Se definen extendiendo core.models.SoftDeleteModel (baja lógica, RN-09).
TODO(HU-07): ListaPrecios y Precio.
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from core.models import SoftDeleteModel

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
