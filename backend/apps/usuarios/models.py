"""Usuario: modelo de usuario propio, login por email, un rol por usuario."""

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from core.models import TimeStampedModel


class Rol(models.TextChoices):
    ADMIN = "ADMIN", "Administrador"
    OPERADOR = "OPERADOR", "Operador"
    CLIENTE = "CLIENTE", "Cliente"


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        """Los emails no distinguen mayúsculas: pasa la dirección a minúsculas y quita espacios.

        Por defecto Django solo pasa a minúsculas el dominio (#105).
        """
        return (email or "").strip().lower()

    def get_by_natural_key(self, username):
        # Lo usa authenticate(): permite el login sin importar las mayúsculas que se escriban.
        return self.get(**{self.model.USERNAME_FIELD: self.normalize_email(username)})

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("El email es obligatorio")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("rol", Rol.ADMIN)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Un superusuario necesita is_staff=True e is_superuser=True")
        return self._create_user(email, password, **extra_fields)


class Usuario(AbstractUser, TimeStampedModel):
    """Un usuario de la plataforma.

    - Login con email (sin username). El email se guarda en minúsculas y es único
      sin distinguir mayúsculas, también en la base de datos (#105).
    - `is_active` de AbstractUser es el indicador "activo" (baja lógica, RN-09).
    - Un usuario CLIENTE pertenece a un comercio (`cliente`); ADMIN y OPERADOR no tienen.
      Lo exige un CHECK en la base; services.py y clean() (admin) dan el mensaje claro.
    """

    username = None
    first_name = None
    last_name = None

    email = models.EmailField("email", unique=True)
    nombre = models.CharField(max_length=150)
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.CLIENTE)
    cliente = models.ForeignKey(
        "clientes.Cliente",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="usuarios",
        help_text="Comercio del usuario. Obligatorio si el rol es Cliente.",
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nombre"]

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["email"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="usuario_email_unico_sin_mayusculas",
                violation_error_message="Ya existe un usuario con este email.",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(rol=Rol.CLIENTE, cliente__isnull=False)
                    | (~models.Q(rol=Rol.CLIENTE) & models.Q(cliente__isnull=True))
                ),
                name="usuario_cliente_solo_y_siempre_con_comercio",
                violation_error_message=(
                    "Un usuario Cliente tiene que tener comercio y los demás roles no."
                ),
            ),
        ]

    def __str__(self):
        return self.email

    def clean(self):
        super().clean()
        # Import diferido: services importa este módulo.
        from .services import error_vinculo_cliente

        error = error_vinculo_cliente(self.rol, self.cliente_id)
        if error:
            raise ValidationError({"cliente": error})

    def save(self, *args, **kwargs):
        # Cubre todos los caminos de escritura (admin, factories, .save() directo),
        # no solo el manager.
        self.email = self.__class__.objects.normalize_email(self.email)
        super().save(*args, **kwargs)

    @property
    def activo(self) -> bool:
        return self.is_active
