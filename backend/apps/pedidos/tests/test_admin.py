"""Admin de Django de pedidos: solo lectura, con ítems, historial y modificaciones en línea."""

from decimal import Decimal

import pytest
from django.urls import reverse

from apps.pedidos.models import EstadoPedido, Pedido
from apps.usuarios.models import Usuario

from .factories import HistorialEstadoFactory, ItemPedidoFactory, PedidoFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client):
    superusuario = Usuario.objects.create_superuser(
        email="super@example.com", password="x", nombre="Super"
    )
    client.force_login(superusuario)
    return client


@pytest.fixture
def pedido():
    pedido = PedidoFactory(numero="A-1042", total=Decimal("77000.00"))
    ItemPedidoFactory(pedido=pedido, cantidad=2, precio_unitario=Decimal("38500.00"))
    HistorialEstadoFactory(pedido=pedido)
    return pedido


def test_el_listado_muestra_los_pedidos(admin_client, pedido):
    response = admin_client.get(reverse("admin:pedidos_pedido_changelist"))

    assert response.status_code == 200
    assert "A-1042" in response.content.decode()


def test_el_detalle_es_de_solo_lectura_con_items_historial_y_modificaciones(admin_client, pedido):
    response = admin_client.get(reverse("admin:pedidos_pedido_change", args=[pedido.pk]))

    assert response.status_code == 200
    # Sin permiso de cambio, el admin no arma un formulario editable ni botón de guardar.
    assert not response.context["has_change_permission"]
    assert not response.context["has_delete_permission"]
    assert 'name="_save"' not in response.content.decode()
    inlines = {f.opts.model._meta.model_name for f in response.context["inline_admin_formsets"]}
    assert inlines == {"itempedido", "historialestado", "modificacionpedido"}
    item = pedido.items.get()
    assert item.producto.nombre in response.content.decode()


def test_no_se_puede_dar_de_alta_un_pedido(admin_client):
    response = admin_client.get(reverse("admin:pedidos_pedido_add"))

    assert response.status_code == 403


def test_no_se_puede_cambiar_el_estado_desde_el_admin(admin_client, pedido):
    response = admin_client.post(
        reverse("admin:pedidos_pedido_change", args=[pedido.pk]),
        {"estado": EstadoPedido.ENTREGADO},
    )

    assert response.status_code == 403
    pedido.refresh_from_db()
    assert pedido.estado == EstadoPedido.CONFIRMADO


def test_no_se_puede_borrar_un_pedido(admin_client, pedido):
    response = admin_client.post(
        reverse("admin:pedidos_pedido_delete", args=[pedido.pk]), {"post": "yes"}
    )

    assert response.status_code == 403
    assert Pedido.objects.filter(pk=pedido.pk).exists()


def test_el_contador_tambien_es_de_solo_lectura(admin_client):
    response = admin_client.get(reverse("admin:pedidos_contadorpedidos_changelist"))

    assert response.status_code == 200
    assert reverse("admin:pedidos_contadorpedidos_add") not in response.content.decode()
