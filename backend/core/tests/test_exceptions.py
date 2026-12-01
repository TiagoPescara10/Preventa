import pytest

from core.exceptions import (
    AccesoDenegadoError,
    ConflictoError,
    ReglaDeNegocioError,
    exception_handler,
)


def test_regla_de_negocio_devuelve_400_con_codigo_y_detalle():
    response = exception_handler(ReglaDeNegocioError("RN-00", "Ejemplo"), {})

    assert response.status_code == 400
    assert response.data == {"codigo": "RN-00", "detalle": "Ejemplo"}


def test_conflicto_devuelve_409():
    response = exception_handler(ConflictoError("RN-00", "Ejemplo"), {})

    assert response.status_code == 409


def test_acceso_denegado_devuelve_403_con_codigo_y_detalle():
    response = exception_handler(AccesoDenegadoError("RN-09", "Comercio inactivo"), {})

    assert response.status_code == 403
    assert response.data == {"codigo": "RN-09", "detalle": "Comercio inactivo"}


def test_regla_de_negocio_no_admite_otros_status():
    with pytest.raises(ValueError, match="400, 403 o 409"):
        ReglaDeNegocioError("RN-00", "Ejemplo", status_code=404)


def test_un_error_de_un_item_agrega_el_id_del_producto():
    response = exception_handler(ReglaDeNegocioError("RN-07", "Repetido", item=42), {})

    assert response.status_code == 400
    assert response.data == {"codigo": "RN-07", "detalle": "Repetido", "item": 42}
