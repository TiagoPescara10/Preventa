# API

- Base: `/api/v1/`
- Documentación interactiva (Swagger UI): `/api/docs/` — local: <http://localhost:8000/api/docs/>
- Documentación de lectura (Redoc): `/api/redoc/` — local: <http://localhost:8000/api/redoc/>
- Esquema OpenAPI: `/api/schema/`

### Documentación de la API (Swagger y Redoc)

Cada endpoint tiene un resumen y una descripción: qué hace, quién puede usarlo y qué reglas
RN aplica. Están agrupados en secciones (Autenticación, Usuarios, Zonas, Clientes,
Catálogo, Listas de precios, Pedidos, Panel y Sistema) y traen ejemplos reales de request
y de respuesta, incluidos los errores (400 con `item`, 409 con el código RN, 403, 401 y 429).

Para probar endpoints protegidos en Swagger:

1. Abrí **Autenticación → POST /api/v1/auth/login/**, *Try it out*, y mandá el email y la
   contraseña. Copiá el `access` de la respuesta.
2. Tocá **Authorize** y pegá el `access` solo, sin la palabra `Bearer`.
3. El token queda guardado al recargar (`persistAuthorization`, en el `localStorage` de la
   página) hasta que vence a los 15 minutos o tocás *Logout* en Authorize.

Dónde está cada cosa:

- Descripción general (autenticación, formato de errores, roles, convenciones):
  [`backend/config/api.md`](../backend/config/api.md).
- Resumen, descripción y ejemplos de cada endpoint: `esquema.py` de cada app (`usuarios`,
  `clientes`, `catalogo`, `pedidos`). Las vistas solo los aplican con
  `@extend_schema_view`.
- Esquemas de error comunes, ayudas para los ejemplos y el hook que agrega 401, 403 y 404
  a cada operación: [`backend/core/esquema.py`](../backend/core/esquema.py).
- Tests: [`core/tests/test_esquema_api.py`](../backend/core/tests/test_esquema_api.py).
  Verifica que todo endpoint tenga resumen, descripción y sección, que
  `spectacular --validate --fail-on-warn` no dé advertencias y que cada ejemplo respete su
  esquema. Además reproduce contra la API los errores principales y los compara con su
  ejemplo.

Si agregás un endpoint, documentalo en el `esquema.py` de su app: si falta, el test falla.

## Autenticación

JWT con `djangorestframework-simplejwt`:

| Token | Duración | Dónde viaja |
|---|---|---|
| Access | 15 minutos | En el body de la respuesta; el frontend lo guarda **en memoria** y lo manda en `Authorization: Bearer <token>` |
| Refresh | 7 días | Solo en una cookie `httpOnly` (`refresh_token`, path `/api/v1/auth/`) |

| Método | Endpoint | Qué hace |
|---|---|---|
| POST | `/api/v1/auth/login/` | `{"email", "password"}` → `{"access", "usuario"}` + cookie de refresh |
| POST | `/api/v1/auth/refresh/` | Con la cookie → `{"access"}` nuevo |
| POST | `/api/v1/auth/logout/` | Invalida el refresh de la cookie (blacklist) y borra la cookie → `204` |
| GET | `/api/v1/auth/me/` | Usuario autenticado |
| GET | `/api/v1/health/` | Chequeo de vida, sin autenticación |
| GET | `/api/v1/health/db/` | Chequeo de la base (UptimeRobot), sin autenticación y con límite de pedidos |

Las llamadas desde el frontend usan `withCredentials: true` para que el navegador mande la cookie.

Detalles:

- Login fallido (password incorrecta, email inexistente o usuario inactivo): `401` con el mismo mensaje genérico, para no revelar si el email existe.
- Refresh sin cookie, con un token inválido o expirado, o con uno invalidado por logout: `401`.
- Logout invalida el refresh en el servidor con la blacklist de simplejwt (`rest_framework_simplejwt.token_blacklist`), así que una copia del token deja de servir aunque no haya expirado. Si no hay cookie o el token ya es inválido, responde `204` igual.
- El access token no se invalida con el logout: sigue sirviendo hasta que expira (máximo 15 minutos). El frontend lo descarta de memoria.

## Errores

- Reglas de negocio: `400` (datos inválidos) o `409` (conflicto con el estado actual) con `{"codigo": "RN-xx", "detalle": "..."}`. Ver [reglas-de-negocio.md](reglas-de-negocio.md).
- Acción no permitida para el rol: `403`.
- Recurso de otro cliente: `404` (no se revela que existe).
