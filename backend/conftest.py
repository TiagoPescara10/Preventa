"""Fixtures compartidas por todos los tests del backend."""

import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _cache_limpio():
    """Cada test arranca con el cache vacío: los contadores del límite de intentos de
    login (throttling) no pasan de un test a otro."""
    cache.clear()
    yield
    cache.clear()
