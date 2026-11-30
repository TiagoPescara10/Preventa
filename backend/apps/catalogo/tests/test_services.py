"""Reglas de negocio y consultas de catalogo (categorías y productos)."""

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.catalogo import selectors, services
from apps.catalogo.models import Categoria, Producto
from core.exceptions import ConflictoError, ReglaDeNegocioError

from .factories import CategoriaFactory, ProductoFactory

pytestmark = pytest.mark.django_db


def datos_producto(categoria, **extra):
    return {
        "codigo": "GAL-001",
        "nombre": "Galletitas de agua",
        "presentacion": "Bulto x20",
        "categoria": categoria,
        **extra,
    }


# --- categorías -----------------------------------------------------------------


def test_crear_y_editar_categoria():
    categoria = services.crear_categoria(nombre="  Bebidas ")
    assert categoria.nombre == "Bebidas"
    assert categoria.activo

    services.editar_categoria(categoria=categoria, nombre=" Bebidas sin alcohol ")

    categoria.refresh_from_db()
    assert categoria.nombre == "Bebidas sin alcohol"


def test_editar_categoria_sin_cambios_no_falla():
    categoria = CategoriaFactory(nombre="Bebidas")

    services.editar_categoria(categoria=categoria)

    categoria.refresh_from_db()
    assert categoria.nombre == "Bebidas"


def test_la_base_rechaza_nombre_de_categoria_repetido_sin_distinguir_mayusculas():
    CategoriaFactory(nombre="Bebidas")

    with pytest.raises(IntegrityError), transaction.atomic():
        Categoria.objects.create(nombre="BEBIDAS")


def test_desactivar_y_activar_categoria_sin_productos_activos():
    categoria = CategoriaFactory()
    ProductoFactory(categoria=categoria, activo=False)

    services.desactivar_categoria(categoria=categoria)
    categoria.refresh_from_db()
    assert not categoria.activo

    services.activar_categoria(categoria=categoria)
    categoria.refresh_from_db()
    assert categoria.activo


def test_desactivar_y_activar_categoria_son_idempotentes():
    categoria = CategoriaFactory(activo=False)
    services.desactivar_categoria(categoria=categoria)
    assert not categoria.activo

    categoria = CategoriaFactory()
    services.activar_categoria(categoria=categoria)
    assert categoria.activo


def test_rn09_no_se_puede_desactivar_una_categoria_con_productos_activos():
    categoria = CategoriaFactory(nombre="Bebidas")
    ProductoFactory.create_batch(3, categoria=categoria)
    ProductoFactory(categoria=categoria, activo=False)

    with pytest.raises(ConflictoError) as exc:
        services.desactivar_categoria(categoria=categoria)

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 409
    assert "Bebidas" in exc.value.detalle
    assert "3 producto(s) activo(s)" in exc.value.detalle
    categoria.refresh_from_db()
    assert categoria.activo


def test_una_categoria_con_productos_no_se_puede_borrar():
    categoria = ProductoFactory().categoria

    with pytest.raises(ProtectedError):
        categoria.delete()


# --- productos ------------------------------------------------------------------


def test_crear_producto_con_stock_cero_por_defecto():
    categoria = CategoriaFactory()

    producto = services.crear_producto(**datos_producto(categoria, codigo=" GAL-001 "))

    producto.refresh_from_db()
    assert producto.codigo == "GAL-001"
    assert producto.categoria == categoria
    assert producto.stock_disponible == 0
    assert producto.activo


def test_crear_producto_con_stock_inicial():
    producto = services.crear_producto(**datos_producto(CategoriaFactory(), stock_disponible=120))

    assert producto.stock_disponible == 120


def test_rn09_no_se_puede_crear_un_producto_en_una_categoria_inactiva():
    categoria = CategoriaFactory(nombre="Bebidas", activo=False)

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_producto(**datos_producto(categoria))

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 400
    assert "Bebidas está inactiva" in exc.value.detalle
    assert not Producto.objects.exists()


def test_editar_producto_cambia_solo_los_campos_recibidos():
    producto = ProductoFactory(nombre="Viejo", presentacion="Bulto x10", stock_disponible=7)

    services.editar_producto(producto=producto, nombre=" Nuevo ")

    producto.refresh_from_db()
    assert producto.nombre == "Nuevo"
    assert producto.presentacion == "Bulto x10"
    assert producto.stock_disponible == 7


def test_editar_producto_cambia_de_categoria():
    producto = ProductoFactory()
    otra = CategoriaFactory()

    services.editar_producto(producto=producto, categoria=otra)

    producto.refresh_from_db()
    assert producto.categoria == otra


def test_rn09_no_se_puede_pasar_un_producto_a_una_categoria_inactiva():
    producto = ProductoFactory()
    original = producto.categoria
    inactiva = CategoriaFactory(nombre="Limpieza", activo=False)

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.editar_producto(producto=producto, categoria=inactiva)

    assert exc.value.codigo == "RN-09"
    producto.refresh_from_db()
    assert producto.categoria == original


def test_un_producto_en_categoria_inactiva_se_edita_sin_cambiarla():
    categoria = CategoriaFactory(activo=False)
    producto = ProductoFactory(categoria=categoria, activo=False)

    services.editar_producto(producto=producto, categoria=categoria, nombre="Renombrado")

    producto.refresh_from_db()
    assert producto.nombre == "Renombrado"
    assert producto.categoria == categoria


def test_la_base_rechaza_codigo_repetido_sin_distinguir_mayusculas():
    ProductoFactory(codigo="GAL-001")

    with pytest.raises(IntegrityError), transaction.atomic():
        ProductoFactory(codigo="gal-001")


def test_la_base_rechaza_stock_negativo():
    producto = ProductoFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Producto.objects.filter(pk=producto.pk).update(stock_disponible=-1)


# --- stock ----------------------------------------------------------------------


def test_actualizar_stock_fija_el_valor_absoluto():
    producto = ProductoFactory(stock_disponible=50)

    services.actualizar_stock(producto=producto, stock_disponible=12)

    assert producto.stock_disponible == 12
    producto.refresh_from_db()
    assert producto.stock_disponible == 12


def test_actualizar_stock_a_cero():
    producto = ProductoFactory(stock_disponible=50)

    services.actualizar_stock(producto=producto, stock_disponible=0)

    producto.refresh_from_db()
    assert producto.stock_disponible == 0


def test_actualizar_stock_de_un_producto_inactivo():
    producto = ProductoFactory(activo=False, stock_disponible=5)

    services.actualizar_stock(producto=producto, stock_disponible=30)

    producto.refresh_from_db()
    assert producto.stock_disponible == 30
    assert not producto.activo


def test_actualizar_stock_negativo_lo_frena_la_base():
    producto = ProductoFactory(stock_disponible=5)

    with pytest.raises(IntegrityError), transaction.atomic():
        services.actualizar_stock(producto=producto, stock_disponible=-1)


# --- activar / desactivar productos (RN-09) -------------------------------------


def test_desactivar_y_activar_producto():
    producto = ProductoFactory()

    services.desactivar_producto(producto=producto)
    producto.refresh_from_db()
    assert not producto.activo

    services.desactivar_producto(producto=producto)  # idempotente
    services.activar_producto(producto=producto)
    producto.refresh_from_db()
    assert producto.activo

    services.activar_producto(producto=producto)  # idempotente
    assert producto.activo


def test_rn09_no_se_puede_activar_un_producto_de_una_categoria_inactiva():
    categoria = CategoriaFactory(nombre="Bebidas", activo=False)
    producto = ProductoFactory(nombre="Agua 2L", categoria=categoria, activo=False)

    with pytest.raises(ConflictoError) as exc:
        services.activar_producto(producto=producto)

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 409
    assert "Agua 2L" in exc.value.detalle
    assert "Bebidas está inactiva" in exc.value.detalle
    producto.refresh_from_db()
    assert not producto.activo


# --- selectors ------------------------------------------------------------------


def test_listar_categorias_filtra_por_activo():
    CategoriaFactory(nombre="Limpieza")
    CategoriaFactory(nombre="Bebidas", activo=False)

    assert [c.nombre for c in selectors.listar_categorias()] == ["Bebidas", "Limpieza"]
    assert [c.nombre for c in selectors.listar_categorias(activo=True)] == ["Limpieza"]
    assert [c.nombre for c in selectors.listar_categorias(activo=False)] == ["Bebidas"]


def test_nombre_de_categoria_en_uso():
    categoria = CategoriaFactory(nombre="Bebidas")

    assert selectors.nombre_de_categoria_en_uso(" bebidas ")
    assert not selectors.nombre_de_categoria_en_uso("bebidas", excluir_id=categoria.pk)
    assert not selectors.nombre_de_categoria_en_uso("Limpieza")


def test_contar_productos_activos():
    categoria = CategoriaFactory()
    ProductoFactory.create_batch(2, categoria=categoria)
    ProductoFactory(categoria=categoria, activo=False)
    ProductoFactory()  # de otra categoría

    assert selectors.contar_productos_activos(categoria) == 2


@pytest.mark.parametrize(
    ("busqueda", "esperados"),
    [
        ("galle", ["Galletitas de agua"]),
        ("GAL-0", ["Galletitas de agua"]),
        ("lav-001", ["Lavandina 1L"]),
        ("  ", ["Galletitas de agua", "Lavandina 1L"]),
        (None, ["Galletitas de agua", "Lavandina 1L"]),
        ("nada", []),
    ],
)
def test_listar_productos_busca_por_nombre_o_codigo(busqueda, esperados):
    ProductoFactory(codigo="LAV-001", nombre="Lavandina 1L")
    ProductoFactory(codigo="GAL-001", nombre="Galletitas de agua")

    productos = selectors.listar_productos(busqueda=busqueda)

    assert [p.nombre for p in productos] == esperados


def test_listar_productos_filtra_por_categoria_y_activo():
    bebidas = CategoriaFactory()
    ProductoFactory(nombre="Agua", categoria=bebidas)
    ProductoFactory(nombre="Soda", categoria=bebidas, activo=False)
    ProductoFactory(nombre="Lavandina")

    assert [p.nombre for p in selectors.listar_productos(categoria_id=bebidas.pk)] == [
        "Agua",
        "Soda",
    ]
    assert [p.nombre for p in selectors.listar_productos(categoria_id=bebidas.pk, activo=True)] == [
        "Agua"
    ]
    assert [p.nombre for p in selectors.listar_productos(activo=False)] == ["Soda"]


def test_codigo_en_uso():
    producto = ProductoFactory(codigo="GAL-001")

    assert selectors.codigo_en_uso(" gal-001 ")
    assert not selectors.codigo_en_uso("GAL-001", excluir_id=producto.pk)
    assert not selectors.codigo_en_uso("GAL-002")
