"""Serializers de clientes: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.catalogo.models import ListaPrecios
from apps.catalogo.serializers import ListaPreciosResumenSerializer
from apps.catalogo.services import error_lista_asignable
from core.validators import normalizar_cuit

from . import selectors
from .models import Cliente, DiaSemana, Zona
from .services import error_zona_asignable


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


# --- clientes -------------------------------------------------------------------


class ZonaResumenSerializer(serializers.ModelSerializer):
    class Meta:
        model = Zona
        fields = ["id", "nombre"]
        read_only_fields = fields


class ClienteSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de clientes."""

    zona = ZonaResumenSerializer(read_only=True)
    lista_precios = ListaPreciosResumenSerializer(read_only=True)

    class Meta:
        model = Cliente
        fields = [
            "id",
            "razon_social",
            "nombre_fantasia",
            "cuit",
            "direccion",
            "localidad",
            "telefono",
            "zona",
            "lista_precios",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = fields


class ClienteResumenSerializer(serializers.ModelSerializer):
    """Comercio dentro de otro recurso (usuario, /me)."""

    zona = ZonaResumenSerializer(read_only=True)

    class Meta:
        model = Cliente
        fields = ["id", "nombre_fantasia", "zona"]
        read_only_fields = fields


class ClienteEscrituraSerializer(serializers.Serializer):
    """Body de alta (todos los campos) y de edición (PATCH, campos opcionales).

    Para editar, pasar el cliente en `context["cliente"]` así su propio CUIT no cuenta
    como repetido y puede conservar su zona o su lista aunque estén inactivas.
    """

    razon_social = serializers.CharField(max_length=150)
    nombre_fantasia = serializers.CharField(max_length=150)
    cuit = serializers.CharField(
        max_length=20, help_text="Con o sin guiones. Se guarda como XX-XXXXXXXX-X."
    )
    direccion = serializers.CharField(max_length=200)
    localidad = serializers.CharField(max_length=100)
    telefono = serializers.CharField(max_length=30)
    zona = serializers.PrimaryKeyRelatedField(
        queryset=Zona.objects.all(),
        error_messages={"does_not_exist": "La zona elegida no existe."},
    )
    lista_precios = serializers.PrimaryKeyRelatedField(
        queryset=ListaPrecios.objects.all(),
        error_messages={"does_not_exist": "La lista de precios elegida no existe."},
    )

    def validate_cuit(self, value):
        try:
            cuit = normalizar_cuit(value)
        except DjangoValidationError as e:
            raise serializers.ValidationError(list(e.messages)) from e
        cliente = self.context.get("cliente")
        if selectors.cuit_en_uso(cuit, excluir_id=cliente.pk if cliente else None):
            raise serializers.ValidationError("Ya existe un cliente con este CUIT.")
        return cuit

    def validate_zona(self, zona):
        cliente = self.context.get("cliente")
        if cliente and cliente.zona_id == zona.pk:
            return zona
        error = error_zona_asignable(zona)
        if error:
            raise serializers.ValidationError(error)
        return zona

    def validate_lista_precios(self, lista):
        cliente = self.context.get("cliente")
        if cliente and cliente.lista_precios_id == lista.pk:
            return lista
        error = error_lista_asignable(lista)
        if error:
            raise serializers.ValidationError(error)
        return lista


class ClienteFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    search = serializers.CharField(
        required=False, help_text="Busca en razón social, nombre de fantasía o CUIT"
    )
    zona = serializers.IntegerField(required=False, min_value=1, help_text="Id de la zona")
    lista_precios = serializers.IntegerField(
        required=False, min_value=1, help_text="Id de la lista de precios"
    )
    activo = serializers.BooleanField(required=False, allow_null=True, default=None)
