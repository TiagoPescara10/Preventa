"""Modelos de la app clientes: Zona y Cliente (el comercio).

Se definen extendiendo core.models.TimeStampedModel / SoftDeleteModel.
"""

from django.contrib.postgres.fields import ArrayField
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from core.models import SoftDeleteModel
from core.validators import validar_cuit


class DiaSemana(models.IntegerChoices):
    """Días de reparto, de lunes a sábado.

    Los valores coinciden con date.weekday() de Python (lunes = 0), así el cálculo
    del próximo reparto de la RN-02 compara directamente con la fecha.
    """

    LUNES = 0, "Lunes"
    MARTES = 1, "Martes"
    MIERCOLES = 2, "Miércoles"
    JUEVES = 3, "Jueves"
    VIERNES = 4, "Viernes"
    SABADO = 5, "Sábado"


class Zona(SoftDeleteModel):
    """Zona de reparto: días de reparto, hora de corte y monto mínimo de pedido.

    - `dias_reparto` se guarda ordenado y sin repetidos (lo asegura services.py).
    - La base exige al menos un día, solo lunes a sábado, nombre único sin distinguir
      mayúsculas y monto mínimo no negativo.
    - Baja lógica (RN-09): no se puede desactivar con clientes activos.
    """

    nombre = models.CharField(max_length=100)
    dias_reparto = ArrayField(models.PositiveSmallIntegerField(choices=DiaSemana.choices))
    hora_corte = models.TimeField(
        help_text="El corte de un reparto es el día anterior a esta hora."
    )
    monto_minimo = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )

    class Meta:
        verbose_name = "zona"
        verbose_name_plural = "zonas"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(
                Lower("nombre"),
                name="zona_nombre_unico_sin_mayusculas",
                violation_error_message="Ya existe una zona con este nombre.",
            ),
            models.CheckConstraint(
                condition=models.Q(dias_reparto__len__gt=0),
                name="zona_con_al_menos_un_dia_de_reparto",
            ),
            models.CheckConstraint(
                condition=models.Q(dias_reparto__contained_by=list(DiaSemana.values)),
                name="zona_dias_de_lunes_a_sabado",
            ),
            models.CheckConstraint(
                condition=models.Q(monto_minimo__gte=0),
                name="zona_monto_minimo_no_negativo",
            ),
        ]

    def __str__(self):
        return self.nombre


class Cliente(SoftDeleteModel):
    """Un comercio (almacén) que hace pedidos. Puede tener varios usuarios de rol CLIENTE.

    - El CUIT se guarda normalizado (XX-XXXXXXXX-X) y es único.
    - La zona y la lista de precios están protegidas: no se pueden borrar si tienen clientes.
    - Ve y paga los precios de su lista (RN-05).
    - Baja lógica (RN-09): un cliente inactivo no puede crear pedidos.
    """

    razon_social = models.CharField(max_length=150)
    nombre_fantasia = models.CharField("nombre de fantasía", max_length=150)
    cuit = models.CharField(
        "CUIT",
        max_length=13,
        unique=True,
        validators=[validar_cuit],
        error_messages={"unique": "Ya existe un cliente con este CUIT."},
    )
    direccion = models.CharField("dirección", max_length=200)
    localidad = models.CharField(max_length=100)
    telefono = models.CharField("teléfono", max_length=30)
    zona = models.ForeignKey(Zona, on_delete=models.PROTECT, related_name="clientes")
    lista_precios = models.ForeignKey(
        "catalogo.ListaPrecios",
        on_delete=models.PROTECT,
        related_name="clientes",
        verbose_name="lista de precios",
    )

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["nombre_fantasia", "id"]

    def __str__(self):
        return f"{self.nombre_fantasia} ({self.cuit})"
