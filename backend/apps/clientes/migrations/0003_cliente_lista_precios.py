# Cliente.lista_precios (HU-07), obligatoria y protegida.
#
# Los clientes que ya existían no tienen lista. En tres pasos:
#   1. Se agrega el campo admitiendo NULL.
#   2. Si hay clientes sin lista, se crea (o se reutiliza) la lista activa "General"
#      y se les asigna. Queda sin precios hasta que el administrador los cargue.
#   3. El campo pasa a ser obligatorio (NOT NULL).

import django.db.models.deletion
from django.db import migrations, models

NOMBRE_LISTA_INICIAL = "General"


def asignar_lista_general(apps, schema_editor):
    Cliente = apps.get_model("clientes", "Cliente")
    ListaPrecios = apps.get_model("catalogo", "ListaPrecios")
    sin_lista = Cliente.objects.filter(lista_precios__isnull=True)
    if not sin_lista.exists():
        return
    lista = ListaPrecios.objects.filter(nombre__iexact=NOMBRE_LISTA_INICIAL).first()
    if lista is None:
        lista = ListaPrecios.objects.create(nombre=NOMBRE_LISTA_INICIAL, activo=True)
    sin_lista.update(lista_precios=lista)


class Migration(migrations.Migration):

    dependencies = [
        ("catalogo", "0002_listas_precios"),
        ("clientes", "0002_cliente"),
    ]

    operations = [
        migrations.AddField(
            model_name="cliente",
            name="lista_precios",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clientes",
                to="catalogo.listaprecios",
                verbose_name="lista de precios",
            ),
        ),
        # Al revertir no hace falta deshacer la asignación: el campo se elimina.
        migrations.RunPython(asignar_lista_general, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="cliente",
            name="lista_precios",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clientes",
                to="catalogo.listaprecios",
                verbose_name="lista de precios",
            ),
        ),
    ]
