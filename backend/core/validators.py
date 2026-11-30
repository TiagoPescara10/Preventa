"""Validadores reutilizables entre apps."""

import re

from django.core.exceptions import ValidationError

_PESOS_CUIT = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
_FORMATO_CUIT = re.compile(r"^(\d{2})-?(\d{8})-?(\d)$")


def digito_verificador_cuit(primeros_diez: str) -> int | None:
    """Dígito verificador (módulo 11) de los primeros 10 dígitos del CUIT.

    Devuelve None si el resultado es 10: ningún CUIT válido termina así (AFIP cambia el
    prefijo a 23, 24 o 33 en esos casos).
    """
    suma = sum(int(d) * p for d, p in zip(primeros_diez, _PESOS_CUIT, strict=True))
    resto = 11 - suma % 11
    if resto == 11:
        return 0
    if resto == 10:
        return None
    return resto


def normalizar_cuit(valor: str) -> str:
    """Valida un CUIT y lo devuelve como XX-XXXXXXXX-X.

    Acepta el número con o sin guiones (y con espacios alrededor). Lanza ValidationError
    si el formato no es válido o si el dígito verificador no coincide.
    """
    coincidencia = _FORMATO_CUIT.match((valor or "").strip())
    if not coincidencia:
        raise ValidationError(
            "El CUIT debe tener 11 dígitos, con o sin guiones (XX-XXXXXXXX-X).",
            code="cuit_formato",
        )
    prefijo, numero, verificador = coincidencia.groups()
    if digito_verificador_cuit(prefijo + numero) != int(verificador):
        raise ValidationError(
            "El CUIT no es válido: el dígito verificador no coincide.", code="cuit_verificador"
        )
    return f"{prefijo}-{numero}-{verificador}"


def validar_cuit(valor: str) -> None:
    """Validador de campo de Django: el CUIT tiene que estar ya normalizado (XX-XXXXXXXX-X)."""
    if normalizar_cuit(valor) != valor:
        raise ValidationError("Guardá el CUIT con el formato XX-XXXXXXXX-X.", code="cuit_formato")
