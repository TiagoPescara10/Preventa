"""Serializers de clientes: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from rest_framework import serializers

from . import selectors
from .models import DiaSemana, Zona


class ZonaSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de zonas."""

    class Meta:
        model = Zona
        fields = [
            "id",
            "nombre",
            "dias_reparto",
            "hora_corte",
            "monto_minimo",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = fields


class ZonaEscrituraSerializer(serializers.Serializer):
    """Body de alta (todos los campos) y de edición (PATCH, campos opcionales).

    Para editar, pasar la zona en `context["zona"]` así el nombre propio no cuenta
    como repetido.
    """

    nombre = serializers.CharField(max_length=100)
    dias_reparto = serializers.ListField(
        child=serializers.ChoiceField(choices=DiaSemana.choices),
        help_text="Días de reparto: 0 = lunes ... 5 = sábado.",
    )
    hora_corte = serializers.TimeField()
    monto_minimo = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)

    def validate_nombre(self, value):
        nombre = value.strip()
        if not nombre:
            raise serializers.ValidationError("Ingresá el nombre de la zona.")
        zona = self.context.get("zona")
        if selectors.nombre_de_zona_en_uso(nombre, excluir_id=zona.pk if zona else None):
            raise serializers.ValidationError("Ya existe una zona con este nombre.")
        return nombre

    def validate_dias_reparto(self, value):
        if not value:
            raise serializers.ValidationError("Elegí al menos un día de reparto.")
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Hay días de reparto repetidos.")
        return value


class ZonaFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    activo = serializers.BooleanField(required=False, allow_null=True, default=None)
