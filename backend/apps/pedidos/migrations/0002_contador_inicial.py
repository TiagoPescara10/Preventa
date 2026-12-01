"""Crea el contador del prefijo A para que el primer pedido sea el A-1001 (RN-14)."""

from django.db import migrations

PREFIJO = "A"
ULTIMO_INICIAL = 1000  # el siguiente es el A-1001


def crear_contador(apps, schema_editor):
    ContadorPedidos = apps.get_model("pedidos", "ContadorPedidos")
    ContadorPedidos.objects.get_or_create(prefijo=PREFIJO, defaults={"ultimo": ULTIMO_INICIAL})


def borrar_contador(apps, schema_editor):
    ContadorPedidos = apps.get_model("pedidos", "ContadorPedidos")
    ContadorPedidos.objects.filter(prefijo=PREFIJO).delete()


class Migration(migrations.Migration):
    dependencies = [("pedidos", "0001_pedido_item_historial")]

    operations = [migrations.RunPython(crear_contador, borrar_contador)]
