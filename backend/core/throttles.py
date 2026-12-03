"""Límite de pedidos del chequeo de la base (GET /api/v1/health/db/). Las tasas están en
settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].

El endpoint es público y cada llamada consulta la base: sin límite, cualquiera podría
usarlo para cargarla. UptimeRobot lo llama una vez cada 5 minutos, muy por debajo de los
dos límites.

- Por IP (`health_db_ip`): frena a un cliente que lo llama en loop.
- En total (`health_db_total`): un techo para todos los clientes juntos. No depende de la
  IP, que se puede falsear llamando directo a Render (ver NUM_PROXIES en
  docs/seguridad.md).
"""

from rest_framework.throttling import SimpleRateThrottle


class HealthDbPorIP(SimpleRateThrottle):
    scope = "health_db_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class HealthDbTotal(SimpleRateThrottle):
    scope = "health_db_total"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": "todos"}
