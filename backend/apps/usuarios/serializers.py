"""Serializers de Usuario: validación de la entrada y forma de la salida.

Ningún serializer de acá devuelve la contraseña: en la entrada es write_only.
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.clientes.models import Cliente
from apps.clientes.serializers import ClienteResumenSerializer

from .models import Rol, Usuario
from .services import error_comercio_asignable, error_vinculo_cliente


class UsuarioSerializer(serializers.ModelSerializer):
    """Forma que usan los endpoints de auth (login, /me).

    `comercio` es el cliente del usuario (id, nombre de fantasía y zona) si el rol es
    CLIENTE; para ADMIN y OPERADOR es null.
    """

    comercio = serializers.SerializerMethodField()

    class Meta:
        model = Usuario
        fields = ["id", "email", "nombre", "rol", "comercio"]
        read_only_fields = fields

    @extend_schema_field(ClienteResumenSerializer(allow_null=True))
    def get_comercio(self, usuario):
        if usuario.rol != Rol.CLIENTE or usuario.cliente is None:
            return None
        return ClienteResumenSerializer(usuario.cliente).data


class UsuarioAdminSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de gestión de usuarios."""

    activo = serializers.BooleanField(source="is_active", read_only=True)
    cliente = ClienteResumenSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Usuario
        fields = [
            "id",
            "email",
            "nombre",
            "rol",
            "cliente",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = fields


def _campo_cliente(**kwargs):
    return serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.all(),
        allow_null=True,
        error_messages={"does_not_exist": "El comercio elegido no existe."},
        help_text="Id del comercio. Obligatorio si el rol es Cliente; null para los demás.",
        **kwargs,
    )


class UsuarioCrearSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    cliente = _campo_cliente(required=False, default=None)

    class Meta:
        model = Usuario
        fields = ["email", "nombre", "rol", "cliente", "password"]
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
        cliente = attrs.get("cliente")
        error = error_vinculo_cliente(attrs["rol"], getattr(cliente, "pk", None))
        error = error or (error_comercio_asignable(cliente) if cliente else None)
        if error:
            raise serializers.ValidationError({"cliente": error})
        candidato = Usuario(email=attrs["email"], nombre=attrs["nombre"], rol=attrs["rol"])
        try:
            validate_password(attrs["password"], user=candidato)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)}) from e
        return attrs


class UsuarioEditarSerializer(serializers.Serializer):
    """Body del PATCH: nombre, rol y comercio. Otros campos (email, password...) se ignoran.

    Pasar el usuario en `context["usuario"]` para validar el vínculo con el comercio sobre
    el resultado. Si pasa de Cliente a otro rol sin mandar `cliente`, se desvincula solo.
    """

    nombre = serializers.CharField(max_length=150, required=False)
    rol = serializers.ChoiceField(choices=Rol.choices, required=False)
    cliente = _campo_cliente(required=False)

    def validate(self, attrs):
        usuario = self.context["usuario"]
        rol = attrs.get("rol", usuario.rol)
        if "cliente" in attrs:
            cliente_id = getattr(attrs["cliente"], "pk", None)
            if attrs["cliente"] is not None and cliente_id != usuario.cliente_id:
                error = error_comercio_asignable(attrs["cliente"])
                if error:
                    raise serializers.ValidationError({"cliente": error})
        elif rol != Rol.CLIENTE:
            cliente_id = None  # se desvincula solo (ver services.editar_usuario)
        else:
            cliente_id = usuario.cliente_id
        error = error_vinculo_cliente(rol, cliente_id)
        if error:
            raise serializers.ValidationError({"cliente": error})
        return attrs


class UsuarioFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    search = serializers.CharField(required=False, help_text="Busca en email o nombre")
    rol = serializers.ChoiceField(choices=Rol.choices, required=False)
    activo = serializers.BooleanField(required=False, allow_null=True, default=None)
