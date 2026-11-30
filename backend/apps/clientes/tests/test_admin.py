"""Admin de Django de clientes."""

import pytest
from django.urls import reverse

from apps.usuarios.models import Usuario

from .factories import ZonaFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client):
    superusuario = Usuario.objects.create_superuser(
        email="super@example.com", password="x", nombre="Super"
    )
    client.force_login(superusuario)
    return client


def test_el_admin_muestra_activo_como_solo_lectura(admin_client):
    zona = ZonaFactory()

    response = admin_client.get(reverse("admin:clientes_zona_change", args=[zona.pk]))

    assert response.status_code == 200
    assert "activo" not in response.context["adminform"].form.fields


def test_el_admin_no_puede_desactivar_una_zona(admin_client):
    # RN-09: activar y desactivar solo pasa por la API (services.desactivar_zona).
    zona = ZonaFactory(nombre="Zona Norte")

    response = admin_client.post(
        reverse("admin:clientes_zona_change", args=[zona.pk]),
        {
            "nombre": "Zona Norte editada",
            "dias_reparto": "1,4",
            "hora_corte": "18:00",
            "monto_minimo": "150000.00",
            "activo": "",  # intento de desactivarla
        },
    )

    assert response.status_code == 302
    zona.refresh_from_db()
    assert zona.nombre == "Zona Norte editada"  # el resto de los campos sí se edita
    assert zona.activo
