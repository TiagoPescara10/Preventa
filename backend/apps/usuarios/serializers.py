"""Serializers de Usuario: validación de la entrada y forma de la salida.

Ningún serializer de acá devuelve la contraseña: en la entrada es write_only.
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Rol, Usuario


class UsuarioSerializer(serializers.ModelSerializer):
    """Forma que usan los endpoints de auth (login, /me)."""

    class Meta:
        model = Usuario
        fields = ["id", "email", "nombre", "rol"]
        read_only_fields = fields


class UsuarioAdminSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de gestión de usuarios."""

    activo = serializers.BooleanField(source="is_active", read_only=True)

    class Meta:
        model = Usuario
        fields = ["id", "email", "nombre", "rol", "activo", "creado_en", "actualizado_en"]
        read_only_fields = fields


class UsuarioCrearSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = Usuario
        fields = ["email", "nombre", "rol", "password"]
        extra_kwargs = {
            "rol": {"required": True},
            # Lo reemplaza validate_email, que no distingue mayúsculas (#105).
            "email": {"validators": []},
        }

    def validate_email(self, value):
        email = Usuario.objects.normalize_email(value)
        if Usuario.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("Ya existe un usuario con este email.")
        return email

    def validate(self, attrs):
        # Instancia sin guardar para que UserAttributeSimilarityValidator pueda comparar
        # la contraseña con el email y el nombre.
        candidato = Usuario(email=attrs["email"], nombre=attrs["nombre"], rol=attrs["rol"])
        try:
            validate_password(attrs["password"], user=candidato)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)}) from e
        return attrs


class UsuarioEditarSerializer(serializers.Serializer):
    """Body del PATCH. Solo nombre y rol; cualquier otro campo (email, password...) se ignora."""

    nombre = serializers.CharField(max_length=150, required=False)
    rol = serializers.ChoiceField(choices=Rol.choices, required=False)


class UsuarioFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    search = serializers.CharField(required=False, help_text="Busca en email o nombre")
    rol = serializers.ChoiceField(choices=Rol.choices, required=False)
    activo = serializers.BooleanField(required=False, allow_null=True, default=None)
