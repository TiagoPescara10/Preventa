"""Tests de reglas de negocio de los services de usuarios."""

import pytest

from apps.clientes.tests.factories import ClienteFactory
from apps.usuarios import selectors, services
from apps.usuarios.models import Rol
from core.exceptions import ConflictoError, ReglaDeNegocioError

from .factories import UsuarioFactory

pytestmark = pytest.mark.django_db


# --- crear --------------------------------------------------------------------


def test_crear_usuario_guarda_el_password_hasheado():
    usuario = services.crear_usuario(
        email="ana@Example.com", nombre="Ana", rol=Rol.OPERADOR, password="una-clave-larga-42"
    )

    assert usuario.email == "ana@example.com"
    assert usuario.rol == Rol.OPERADOR
    assert usuario.is_active
    assert usuario.password != "una-clave-larga-42"
    assert usuario.check_password("una-clave-larga-42")


def test_crear_usuario_cliente_con_su_comercio():
    comercio = ClienteFactory()

    usuario = services.crear_usuario(
        email="almacen@example.com",
        nombre="Almacén",
        rol=Rol.CLIENTE,
        password="clave-larga-42",
        cliente=comercio,
    )

    usuario.refresh_from_db()
    assert usuario.cliente == comercio


def test_un_comercio_puede_tener_varios_usuarios():
    comercio = ClienteFactory()
    UsuarioFactory(rol=Rol.CLIENTE, cliente=comercio)
    UsuarioFactory(rol=Rol.CLIENTE, cliente=comercio)

    assert comercio.usuarios.count() == 2


def test_crear_usuario_cliente_sin_comercio_falla():
    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_usuario(
            email="almacen@example.com", nombre="Almacén", rol=Rol.CLIENTE, password="clave-42"
        )

    assert exc.value.codigo == "VINCULO_CLIENTE"
    assert exc.value.status_code == 400
    assert "vinculado a un comercio" in exc.value.detalle


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_u_operador_no_pueden_tener_comercio(rol):
    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_usuario(
            email="x@example.com",
            nombre="X",
            rol=rol,
            password="clave-42",
            cliente=ClienteFactory(),
        )

    assert "Solo los usuarios de rol Cliente" in exc.value.detalle


def test_editar_pasar_de_cliente_a_operador_desvincula_el_comercio():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    assert usuario.cliente is not None

    services.editar_usuario(usuario=usuario, actor=admin, rol=Rol.OPERADOR)

    usuario.refresh_from_db()
    assert usuario.rol == Rol.OPERADOR
    assert usuario.cliente is None


def test_editar_pasar_a_cliente_exige_comercio():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    operador = UsuarioFactory(rol=Rol.OPERADOR)

    with pytest.raises(ReglaDeNegocioError):
        services.editar_usuario(usuario=operador, actor=admin, rol=Rol.CLIENTE)

    comercio = ClienteFactory()
    services.editar_usuario(usuario=operador, actor=admin, rol=Rol.CLIENTE, cliente=comercio)
    operador.refresh_from_db()
    assert (operador.rol, operador.cliente) == (Rol.CLIENTE, comercio)


def test_editar_cambia_el_comercio_de_un_cliente():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    otro = ClienteFactory()

    services.editar_usuario(usuario=usuario, actor=admin, cliente=otro)

    usuario.refresh_from_db()
    assert usuario.cliente == otro


def test_editar_no_puede_dejar_a_un_cliente_sin_comercio():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    comercio = usuario.cliente

    with pytest.raises(ReglaDeNegocioError):
        services.editar_usuario(usuario=usuario, actor=admin, cliente=None)

    usuario.refresh_from_db()
    assert usuario.cliente == comercio


def test_editar_no_puede_darle_comercio_a_un_operador():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    operador = UsuarioFactory(rol=Rol.OPERADOR)

    with pytest.raises(ReglaDeNegocioError):
        services.editar_usuario(usuario=operador, actor=admin, cliente=ClienteFactory())


def test_el_modelo_valida_el_vinculo_en_clean():
    # Lo usa el admin de Django, que no pasa por services.
    from django.core.exceptions import ValidationError

    usuario = UsuarioFactory.build(rol=Rol.CLIENTE, cliente=None)

    with pytest.raises(ValidationError) as exc:
        usuario.clean()

    assert "cliente" in exc.value.message_dict


# --- editar -------------------------------------------------------------------


def test_editar_cambia_nombre_y_rol():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)

    services.editar_usuario(usuario=usuario, actor=admin, nombre="Nuevo", rol=Rol.OPERADOR)

    usuario.refresh_from_db()
    assert usuario.nombre == "Nuevo"
    assert usuario.rol == Rol.OPERADOR


def test_rn15_admin_no_puede_quitarse_el_rol_admin():
    admin = UsuarioFactory(rol=Rol.ADMIN)

    with pytest.raises(ConflictoError) as exc:
        services.editar_usuario(usuario=admin, actor=admin, rol=Rol.OPERADOR)

    assert exc.value.codigo == "RN-15"
    admin.refresh_from_db()
    assert admin.rol == Rol.ADMIN


def test_rn15_admin_puede_editar_su_nombre_y_mantener_rol_admin():
    admin = UsuarioFactory(rol=Rol.ADMIN)

    services.editar_usuario(usuario=admin, actor=admin, nombre="Yo", rol=Rol.ADMIN)

    admin.refresh_from_db()
    assert admin.nombre == "Yo"
    assert admin.rol == Rol.ADMIN


def test_rn15_admin_puede_quitar_el_rol_admin_a_otro_admin():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    otro = UsuarioFactory(rol=Rol.ADMIN)

    services.editar_usuario(usuario=otro, actor=admin, rol=Rol.OPERADOR)

    otro.refresh_from_db()
    assert otro.rol == Rol.OPERADOR


# --- activar / desactivar (RN-09) ---------------------------------------------


def test_rn09_desactivar_es_baja_logica():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory()

    services.desactivar_usuario(usuario=usuario, actor=admin)

    usuario.refresh_from_db()
    assert not usuario.is_active  # sigue en la tabla, solo desactivado


def test_rn15_admin_no_puede_desactivarse_a_si_mismo():
    admin = UsuarioFactory(rol=Rol.ADMIN)

    with pytest.raises(ConflictoError) as exc:
        services.desactivar_usuario(usuario=admin, actor=admin)

    assert exc.value.codigo == "RN-15"
    admin.refresh_from_db()
    assert admin.is_active


def test_rn15_admin_puede_desactivar_a_otro_admin():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    otro = UsuarioFactory(rol=Rol.ADMIN)

    services.desactivar_usuario(usuario=otro, actor=admin)

    otro.refresh_from_db()
    assert not otro.is_active


def test_rn09_activar_reactiva_un_usuario():
    usuario = UsuarioFactory(is_active=False)

    services.activar_usuario(usuario=usuario)

    usuario.refresh_from_db()
    assert usuario.is_active


def test_activar_y_desactivar_son_idempotentes():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory()

    services.activar_usuario(usuario=usuario)
    services.desactivar_usuario(usuario=usuario, actor=admin)
    services.desactivar_usuario(usuario=usuario, actor=admin)

    usuario.refresh_from_db()
    assert not usuario.is_active


# --- selectors ----------------------------------------------------------------


def test_listar_usuarios_filtra_por_busqueda_rol_y_activo():
    ana = UsuarioFactory(email="ana@example.com", nombre="Ana Pérez", rol=Rol.OPERADOR)
    UsuarioFactory(email="beto@example.com", nombre="Beto", rol=Rol.CLIENTE)
    inactiva = UsuarioFactory(email="carla@example.com", nombre="Carla Ana", is_active=False)

    assert set(selectors.listar_usuarios(busqueda="ANA")) == {ana, inactiva}
    assert list(selectors.listar_usuarios(busqueda="ana@")) == [ana]
    assert list(selectors.listar_usuarios(rol=Rol.OPERADOR)) == [ana]
    assert list(selectors.listar_usuarios(activo=False)) == [inactiva]
    assert list(selectors.listar_usuarios(busqueda="ana", activo=True)) == [ana]


# --- vínculo con el comercio: comercio inactivo (RN-09) y CHECK de la base -------


def test_rn09_no_se_crea_un_usuario_de_un_comercio_inactivo():
    comercio = ClienteFactory(nombre_fantasia="Kiosco Pepe", activo=False)

    with pytest.raises(ReglaDeNegocioError) as exc:
        services.crear_usuario(
            email="pepe@example.com",
            nombre="Pepe",
            rol=Rol.CLIENTE,
            password="clave-larga-42",
            cliente=comercio,
        )

    assert exc.value.codigo == "RN-09"
    assert exc.value.status_code == 400
    assert "Kiosco Pepe está inactivo" in exc.value.detalle


def test_rn09_no_se_pasa_un_usuario_a_un_comercio_inactivo():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    original = usuario.cliente

    with pytest.raises(ReglaDeNegocioError):
        services.editar_usuario(usuario=usuario, actor=admin, cliente=ClienteFactory(activo=False))

    usuario.refresh_from_db()
    assert usuario.cliente == original


def test_si_su_comercio_se_desactiva_el_usuario_se_puede_seguir_editando():
    admin = UsuarioFactory(rol=Rol.ADMIN)
    usuario = UsuarioFactory(rol=Rol.CLIENTE)
    usuario.cliente.desactivar()

    services.editar_usuario(
        usuario=usuario, actor=admin, nombre="Nuevo nombre", cliente=usuario.cliente
    )

    usuario.refresh_from_db()
    assert usuario.nombre == "Nuevo nombre"


@pytest.mark.parametrize(
    ("rol", "con_comercio"),
    [(Rol.CLIENTE, False), (Rol.ADMIN, True), (Rol.OPERADOR, True)],
)
def test_la_base_exige_el_vinculo_con_el_comercio(rol, con_comercio):
    from django.db import IntegrityError, transaction

    comercio = ClienteFactory() if con_comercio else None

    with pytest.raises(IntegrityError), transaction.atomic():
        UsuarioFactory(rol=rol, cliente=comercio)


def test_la_base_acepta_los_vinculos_validos():
    assert UsuarioFactory(rol=Rol.CLIENTE).cliente is not None
    assert UsuarioFactory(rol=Rol.OPERADOR).cliente is None
    assert UsuarioFactory(rol=Rol.ADMIN).cliente is None
