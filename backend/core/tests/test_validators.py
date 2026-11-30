"""Validador de CUIT (formato y dígito verificador)."""

import pytest
from django.core.exceptions import ValidationError

from core.validators import digito_verificador_cuit, normalizar_cuit, validar_cuit


@pytest.mark.parametrize(
    ("entrada", "normalizado"),
    [
        ("20-12345678-6", "20-12345678-6"),
        ("20123456786", "20-12345678-6"),
        ("  30-71234567-1 ", "30-71234567-1"),
        ("30712345671", "30-71234567-1"),
        ("27-38495061-8", "27-38495061-8"),
        ("30-50001091-2", "30-50001091-2"),
        ("20-00000000-1", "20-00000000-1"),
        ("23000000019", "23-00000001-9"),
    ],
)
def test_cuits_validos_se_normalizan(entrada, normalizado):
    assert normalizar_cuit(entrada) == normalizado


@pytest.mark.parametrize(
    "entrada",
    [
        "",
        "20-12345678",  # falta el verificador
        "2012345678",  # 10 dígitos
        "201234567860",  # 12 dígitos
        "20.12345678.6",  # separador que no es guion
        "20 12345678 6",
        "2O-12345678-6",  # letra O en vez de cero
        "20-1234567-86",  # guiones en otro lugar
    ],
)
def test_cuits_con_formato_invalido(entrada):
    with pytest.raises(ValidationError) as exc:
        normalizar_cuit(entrada)

    assert exc.value.code == "cuit_formato"


@pytest.mark.parametrize(
    "entrada",
    [
        "20-12345678-7",  # verificador correcto: 6
        "30-71234567-0",  # verificador correcto: 1
        "20-12345693-0",  # ningún verificador es válido para esta base (el módulo da 10)
        "20-12345693-9",
    ],
)
def test_cuits_con_digito_verificador_incorrecto(entrada):
    with pytest.raises(ValidationError) as exc:
        normalizar_cuit(entrada)

    assert exc.value.code == "cuit_verificador"


def test_digito_verificador():
    assert digito_verificador_cuit("2012345678") == 6
    assert digito_verificador_cuit("2000000000") == 1
    assert digito_verificador_cuit("2012345693") is None  # el módulo da 10


def test_validar_cuit_exige_el_formato_normalizado():
    validar_cuit("20-12345678-6")

    with pytest.raises(ValidationError):
        validar_cuit("20123456786")
