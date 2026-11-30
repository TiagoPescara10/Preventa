import factory

from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios.models import Rol, Usuario


class UsuarioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Usuario
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"usuario{n}@example.com")
    nombre = factory.Faker("name", locale="es_AR")
    rol = Rol.CLIENTE
    # Un usuario CLIENTE siempre tiene comercio; ADMIN y OPERADOR no.
    cliente = factory.Maybe(
        factory.LazyAttribute(lambda o: o.rol == Rol.CLIENTE),
        yes_declaration=factory.SubFactory(ClienteFactory),
        no_declaration=None,
    )
    password = factory.PostGenerationMethodCall("set_password", "clave-de-prueba-123")

    @factory.post_generation
    def _save(obj, create, extracted, **kwargs):
        if create:
            obj.save()
