"""Reglas de negocio y consultas de clientes (comercios)."""

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.catalogo.tests.factories import ListaPreciosFactory
from apps.clientes import selectors, services
from apps.clientes.models import Cliente
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory
from core.exceptions import ConflictoError, ReglaDeNegocioError

from .factories import ClienteFactory, ZonaFactory

pytestmark = pytest.mark.django_db


def datos_cliente(zona, lista=None, **extra):
    return {
        "razon_social": "Rosa Gómez S.R.L.",
        "nombre_fantasia": "Almacén Doña Rosa",
        "cuit": "30-71234567-1",
        "direccion": "San Martín 450",
        "localidad": "Villa María",
        "telefono": "0353 452-1234",
        "zona": zona,
        "lista_precios": lista or ListaPreciosFactory(),
        **extra,
    }


# --- crear y editar -------------------------------------------------------------


def test_crear_cliente():
    zona = ZonaFactory()

    cliente = services.crear_cliente(**datos_cliente(zona))

    cliente.refresh_from_db()
    assert cliente.nombre_fantasia == "Almacén Doña Rosa"
    assert cliente.cuit == "30-71234567-1"
    assert cliente.zona == zona
    assert cliente.activo


def test_rn09_no_se_puede_crear_un_cliente_en_una_zona_inactiva():
    zona = ZonaFactory(nombre="Zona Sur", activo=False)

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_cliente(**datos_cliente(zona))

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 400
    assert "Zona Sur está inactiva" in exc.value.detalle
    assert not Cliente.objects.exists()


def test_editar_cliente_cambia_solo_los_campos_recibidos():
    cliente = ClienteFactory(nombre_fantasia="Viejo", localidad="Villa María")

    services.editar_cliente(cliente=cliente, nombre_fantasia="Nuevo", telefono="351 555-0000")

    cliente.refresh_from_db()
    assert cliente.nombre_fantasia == "Nuevo"
    assert cliente.telefono == "351 555-0000"
    assert cliente.localidad == "Villa María"


def test_editar_cliente_cambia_de_zona():
    cliente = ClienteFactory()
    otra = ZonaFactory()

    services.editar_cliente(cliente=cliente, zona=otra)

    cliente.refresh_from_db()
    assert cliente.zona == otra


def test_rn09_editar_no_puede_pasar_el_cliente_a_una_zona_inactiva():
    cliente = ClienteFactory()
    zona_original = cliente.zona

    with pytest.raises(ReglaDeNegocioError):
        services.editar_cliente(cliente=cliente, zona=ZonaFactory(activo=False))

    cliente.refresh_from_db()
    assert cliente.zona == zona_original


def test_un_cliente_en_zona_inactiva_puede_editar_otros_datos_sin_cambiar_de_zona():
    zona = ZonaFactory()
    cliente = ClienteFactory(zona=zona, activo=False)
    zona.desactivar()

    services.editar_cliente(cliente=cliente, zona=zona, telefono="351 000-0000")

    cliente.refresh_from_db()
    assert cliente.telefono == "351 000-0000"


# --- RN-09 · baja lógica --------------------------------------------------------


def test_rn09_desactivar_y_activar_cliente_son_idempotentes():
    cliente = ClienteFactory()

    services.desactivar_cliente(cliente=cliente)
    services.desactivar_cliente(cliente=cliente)
    cliente.refresh_from_db()
    assert not cliente.activo
    assert Cliente.objects.filter(pk=cliente.pk).exists()  # no se borra

    services.activar_cliente(cliente=cliente)
    services.activar_cliente(cliente=cliente)
    cliente.refresh_from_db()
    assert cliente.activo


def test_rn09_no_se_activa_un_cliente_de_una_zona_inactiva():
    zona = ZonaFactory(nombre="Zona Sur")
    cliente = ClienteFactory(zona=zona, nombre_fantasia="Kiosco Pepe", activo=False)
    zona.desactivar()

    with pytest.raises(ConflictoError) as exc:
        services.activar_cliente(cliente=cliente)

    assert exc.value.codigo == "RN-09"
    assert "Kiosco Pepe" in exc.value.detalle
    assert "Zona Sur" in exc.value.detalle
    cliente.refresh_from_db()
    assert not cliente.activo


def test_la_zona_de_un_cliente_esta_protegida():
    cliente = ClienteFactory()

    with pytest.raises(ProtectedError), transaction.atomic():
        cliente.zona.delete()


def test_un_cliente_con_usuarios_esta_protegido():
    usuario = UsuarioFactory(rol=Rol.CLIENTE)

    with pytest.raises(ProtectedError), transaction.atomic():
        usuario.cliente.delete()


def test_la_base_rechaza_cuits_repetidos():
    ClienteFactory(cuit="30-71234567-1")

    with pytest.raises(IntegrityError), transaction.atomic():
        ClienteFactory(cuit="30-71234567-1")


# --- selectors ------------------------------------------------------------------


def test_listar_clientes_ordena_por_nombre_de_fantasia():
    b = ClienteFactory(nombre_fantasia="Bazar Centro")
    a = ClienteFactory(nombre_fantasia="Almacén Doña Rosa")

    assert list(selectors.listar_clientes()) == [a, b]


@pytest.mark.parametrize(
    "busqueda",
    ["doña rosa", "GÓMEZ S.R.L", "30-71234567-1", "30712345671", "71234567", "3071234"],
)
def test_listar_clientes_busca_por_nombre_razon_social_o_cuit(busqueda):
    rosa = ClienteFactory(
        nombre_fantasia="Almacén Doña Rosa", razon_social="Rosa Gómez S.R.L.", cuit="30-71234567-1"
    )
    ClienteFactory(nombre_fantasia="Kiosco Pepe", razon_social="José Pérez", cuit="20-12345678-6")

    assert list(selectors.listar_clientes(busqueda=busqueda)) == [rosa]


def test_listar_clientes_filtra_por_zona_y_activo():
    norte, sur = ZonaFactory(), ZonaFactory()
    activo_norte = ClienteFactory(zona=norte)
    inactivo_norte = ClienteFactory(zona=norte, activo=False)
    ClienteFactory(zona=sur)

    assert set(selectors.listar_clientes(zona_id=norte.pk)) == {activo_norte, inactivo_norte}
    assert list(selectors.listar_clientes(zona_id=norte.pk, activo=True)) == [activo_norte]
    assert list(selectors.listar_clientes(activo=False)) == [inactivo_norte]


def test_rn12_clientes_visibles_segun_el_rol():
    propio, ajeno = ClienteFactory(), ClienteFactory()

    for rol in (Rol.ADMIN, Rol.OPERADOR):
        assert set(selectors.clientes_visibles_para(UsuarioFactory(rol=rol))) == {propio, ajeno}
    usuario_cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=propio)
    assert list(selectors.clientes_visibles_para(usuario_cliente)) == [propio]


def test_rn12_un_cliente_sin_comercio_no_ve_ninguno():
    # La base no lo permite (CHECK); el selector igual se defiende sin devolver todos.
    ClienteFactory()
    usuario = UsuarioFactory.build(rol=Rol.CLIENTE, cliente=None)

    assert not selectors.clientes_visibles_para(usuario).exists()


def test_cuit_en_uso_excluye_al_propio_cliente():
    cliente = ClienteFactory(cuit="30-71234567-1")

    assert selectors.cuit_en_uso("30-71234567-1")
    assert not selectors.cuit_en_uso("30-71234567-1", excluir_id=cliente.pk)
    assert not selectors.cuit_en_uso("20-12345678-6")


# --- lista de precios (HU-07, RN-05 y RN-09) ------------------------------------


def test_crear_cliente_con_su_lista_de_precios():
    lista = ListaPreciosFactory(nombre="Minorista")

    cliente = services.crear_cliente(**datos_cliente(ZonaFactory(), lista))

    cliente.refresh_from_db()
    assert cliente.lista_precios == lista


def test_rn09_no_se_puede_crear_un_cliente_con_una_lista_inactiva():
    lista = ListaPreciosFactory(nombre="Mayorista", activo=False)

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_cliente(**datos_cliente(ZonaFactory(), lista))

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 400
    assert "Mayorista está inactiva" in exc.value.detalle
    assert not Cliente.objects.exists()


def test_editar_cliente_cambia_de_lista():
    cliente = ClienteFactory()
    otra = ListaPreciosFactory()

    services.editar_cliente(cliente=cliente, lista_precios=otra)

    cliente.refresh_from_db()
    assert cliente.lista_precios == otra


def test_rn09_no_se_puede_pasar_un_cliente_a_una_lista_inactiva():
    cliente = ClienteFactory()
    original = cliente.lista_precios

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.editar_cliente(cliente=cliente, lista_precios=ListaPreciosFactory(activo=False))

    assert exc.value.codigo == "RN-09"
    cliente.refresh_from_db()
    assert cliente.lista_precios == original


def test_un_cliente_con_lista_inactiva_puede_editar_otros_datos_sin_cambiarla():
    lista = ListaPreciosFactory()
    cliente = ClienteFactory(lista_precios=lista, activo=False)
    lista.desactivar()

    services.editar_cliente(cliente=cliente, lista_precios=lista, telefono="351 000-0000")

    cliente.refresh_from_db()
    assert cliente.telefono == "351 000-0000"


def test_rn09_no_se_activa_un_cliente_con_lista_inactiva():
    lista = ListaPreciosFactory(nombre="Mayorista")
    cliente = ClienteFactory(lista_precios=lista, nombre_fantasia="Kiosco Pepe", activo=False)
    lista.desactivar()

    with pytest.raises(ConflictoError) as exc:
        services.activar_cliente(cliente=cliente)

    assert exc.value.codigo == "RN-09"
    assert "Kiosco Pepe" in exc.value.detalle
    assert "lista de precios Mayorista está inactiva" in exc.value.detalle
    cliente.refresh_from_db()
    assert not cliente.activo


def test_la_lista_de_un_cliente_es_obligatoria_en_la_base():
    cliente = ClienteFactory()

    with pytest.raises(IntegrityError), transaction.atomic():
        Cliente.objects.filter(pk=cliente.pk).update(lista_precios=None)


def test_listar_clientes_filtra_por_lista():
    minorista = ListaPreciosFactory()
    ClienteFactory(nombre_fantasia="A", lista_precios=minorista)
    ClienteFactory(nombre_fantasia="B")

    assert [
        c.nombre_fantasia for c in selectors.listar_clientes(lista_precios_id=minorista.pk)
    ] == ["A"]
