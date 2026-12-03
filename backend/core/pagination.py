"""Paginación por defecto de los endpoints de listado."""

from rest_framework.pagination import PageNumberPagination


class PaginacionEstandar(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response_schema(self, schema):
        """Esquema del envoltorio para la documentación (Swagger).

        drf-spectacular arma con estos `example` el envoltorio de los ejemplos de cada
        listado. Los de DRF (count 123 y URLs de api.example.org) no son de esta API: acá
        van los de una página con un solo resultado, que es lo que muestran los ejemplos.
        """
        esquema = super().get_paginated_response_schema(schema)
        propiedades = esquema["properties"]
        propiedades["count"] |= {"example": 1, "description": "Total de resultados."}
        propiedades["next"] |= {"example": None, "description": "URL de la página siguiente."}
        propiedades["previous"] |= {
            "example": None,
            "description": "URL de la página anterior.",
        }
        return esquema
