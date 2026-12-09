# API

- Base: `/api/v1/`
- Documentación interactiva en producción:
  - **Swagger UI:** <https://preventa-api.onrender.com/api/docs/>
  - **Redoc:** <https://preventa-api.onrender.com/api/redoc/>
  - Esquema OpenAPI: <https://preventa-api.onrender.com/api/schema/>
- En tu máquina: <http://localhost:8000/api/docs/>, <http://localhost:8000/api/redoc/> y
  <http://localhost:8000/api/schema/>.

La documentación se abre en la URL de Render, no en la de Vercel: a través de
`preventa-eight.vercel.app` la página de `/api/docs/` queda en blanco porque la CSP del
frontend bloquea el JavaScript de Swagger UI (ver «Problemas comunes» en
[deploy.md](deploy.md)).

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
- Permisos de cada endpoint por rol:
  [`core/tests/test_matriz_permisos.py`](../backend/core/tests/test_matriz_permisos.py).
  Falla si una ruta de `/api/v1/` no está en la matriz.

Si agregás un endpoint, documentalo en el `esquema.py` de su app y sumalo a la matriz de
permisos: si falta, los tests fallan.

## Autenticación

JWT con `djangorestframework-simplejwt`:

| Token | Duración | Dónde viaja |
|---|---|---|
| Access | 15 minutos | En el body de la respuesta; el frontend lo guarda **en memoria** y lo manda en `Authorization: Bearer <token>` |
| Refresh | 7 días | Solo en una cookie `httpOnly` (`refresh_token`, path `/api/v1/auth/`) |

Las llamadas desde el frontend usan `withCredentials: true` para que el navegador mande la cookie.

Detalles:

- Login fallido (password incorrecta, email inexistente o usuario inactivo): `401` con el mismo mensaje genérico, para no revelar si el email existe.
- El login tiene límite de intentos: 20 por minuto por IP y 10 por hora por email. Cuentan todos los intentos, buenos y malos. Al pasarlo responde `429` con el header `Retry-After` y el tiempo de espera en el mensaje.
- Login, refresh y logout rechazan con `403` los pedidos cuyo header `Origin` no está en `CSRF_TRUSTED_ORIGINS` (defensa contra CSRF, ver [seguridad.md](seguridad.md)).
- Refresh sin cookie, con un token inválido o expirado, o con uno invalidado por logout: `401`.
- Logout invalida el refresh en el servidor con la blacklist de simplejwt (`rest_framework_simplejwt.token_blacklist`), así que una copia del token deja de servir aunque no haya expirado. Si no hay cookie o el token ya es inválido, responde `204` igual.
- El access token no se invalida con el logout: sigue sirviendo hasta que expira (máximo 15 minutos). El frontend lo descarta de memoria.

## Endpoints

Todos bajo `/api/v1/`. Roles: **A** = ADMIN, **O** = OPERADOR, **C** = CLIENTE.

- Todo endpoint que pide autenticación responde `401` sin access o con uno vencido, y
  `403` si el rol no puede usarlo. No se repiten en la columna de errores.
- Errores con código: `400`, `403` o `409` con `{"codigo": "RN-xx", "detalle": "…"}`. Ver
  [Errores](#errores).
- Ningún recurso se borra: no hay `DELETE`. Se desactiva con `POST …/desactivar/` (RN-09).

### Sistema y autenticación

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `health/` | Público | Chequeo de vida, sin tocar la base (health check de Render) | — |
| GET | `health/db/` | Público | Chequeo de la base (UptimeRobot): `{"status":"ok","base":"ok"}` | `429` (6/min por IP, 30/min en total), `503` si la base no responde |
| POST | `auth/login/` | Público | `{"email", "password"}` → `{"access", "usuario"}` + cookie de refresh | `400`, `401`, `403` (origen), `429` |
| POST | `auth/refresh/` | Público, con la cookie | → `{"access"}` nuevo | `401`, `403` (origen) |
| POST | `auth/logout/` | Público, con la cookie | Invalida el refresh y borra la cookie → `204` | `403` (origen) |
| GET | `auth/me/` | A, O, C | Usuario autenticado | — |

### Usuarios

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `usuarios/` | A | Listar usuarios (paginado) | — |
| POST | `usuarios/` | A | Crear un usuario | `400` (datos; `VINCULO_CLIENTE` si el rol y el comercio no cuadran; RN-09 si el comercio está inactivo) |
| GET | `usuarios/{id}/` | A | Ver un usuario | `404` |
| PATCH | `usuarios/{id}/` | A | Editar nombre, rol o comercio | `400` (ídem crear), `404`, `409` RN-15 (quitarse su propio rol ADMIN) |
| POST | `usuarios/{id}/activar/` | A | Activar | `404` |
| POST | `usuarios/{id}/desactivar/` | A | Desactivar | `404`, `409` RN-15 (desactivarse a sí mismo) |

### Zonas

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `zonas/` | A, O | Listar zonas (sin paginar) | — |
| POST | `zonas/` | A | Crear una zona | `400` |
| GET | `zonas/{id}/` | A, O | Ver una zona | `404` |
| PATCH | `zonas/{id}/` | A | Editar una zona | `400`, `404` |
| POST | `zonas/{id}/activar/` | A | Activar | `404` |
| POST | `zonas/{id}/desactivar/` | A | Desactivar | `404`, `409` RN-09 (tiene clientes activos) |

### Clientes

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `clientes/` | A, O | Listar clientes (paginado) | — |
| POST | `clientes/` | A | Crear un cliente | `400` (datos; RN-09 si la zona o la lista están inactivas) |
| GET | `clientes/{id}/` | A, O, C (solo el suyo) | Ver un cliente | `404` (inexistente, o de otro comercio para C, RN-12) |
| PATCH | `clientes/{id}/` | A | Editar un cliente | `400` (ídem crear), `404` |
| POST | `clientes/{id}/activar/` | A | Activar | `404`, `409` RN-09 (su zona o su lista están inactivas) |
| POST | `clientes/{id}/desactivar/` | A | Desactivar | `404` |

### Catálogo: categorías y productos

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `categorias/` | A, O | Listar categorías (sin paginar) | — |
| POST | `categorias/` | A | Crear una categoría | `400` |
| GET | `categorias/{id}/` | A, O | Ver una categoría | `404` |
| PATCH | `categorias/{id}/` | A | Renombrar | `400`, `404` |
| POST | `categorias/{id}/activar/` | A | Activar | `404` |
| POST | `categorias/{id}/desactivar/` | A | Desactivar | `404`, `409` RN-09 (tiene productos activos) |
| GET | `productos/` | A, O | Listar productos (paginado) | — |
| POST | `productos/` | A | Crear un producto | `400` (datos; RN-09 si la categoría está inactiva) |
| GET | `productos/{id}/` | A, O | Ver un producto | `404` |
| PATCH | `productos/{id}/` | A | Editar un producto | `400` (ídem crear), `404` |
| POST | `productos/{id}/activar/` | A | Activar | `404`, `409` RN-09 (su categoría está inactiva) |
| POST | `productos/{id}/desactivar/` | A | Desactivar | `404` |
| POST | `productos/{id}/stock/` | A, O | Actualizar el stock disponible | `400`, `404` |

### Catálogo para armar pedidos

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `catalogo/` | A, O, C | Productos que se pueden pedir con su precio (paginado). C ve siempre la lista de su comercio y solo si hay stock; A y O eligen la lista con `?lista=` y ven la cantidad | `400` (filtros; A y O sin `lista`), `403` RN-09 (comercio o lista de C inactivos) |
| GET | `catalogo/categorias/` | A, O, C | Categorías con algún producto visible, para el filtro | `400`, `403` RN-09 |
| GET | `catalogo/listas/` | A, O | Listas para elegir con cuál ver el catálogo | — |

### Listas de precios

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `listas-precios/` | A | Listar listas (sin paginar) | — |
| POST | `listas-precios/` | A | Crear una lista | `400` |
| GET | `listas-precios/{id}/` | A | Ver una lista | `404` |
| PATCH | `listas-precios/{id}/` | A | Renombrar | `400`, `404` |
| POST | `listas-precios/{id}/activar/` | A | Activar | `404` |
| POST | `listas-precios/{id}/desactivar/` | A | Desactivar | `404`, `409` RN-09 (asignada a clientes activos) |
| GET | `listas-precios/{id}/precios/` | A | Ver los precios de la lista (paginado) | `404` |
| PATCH | `listas-precios/{id}/precios/` | A | Cargar, cambiar o quitar precios | `400`, `404` |

### Pedidos

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `pedidos/` | A, O, C (solo los suyos) | Listar pedidos (paginado, con filtros) | `400` (filtros) |
| POST | `pedidos/` | A, O (a nombre de un comercio), C (para el suyo) | Confirmar un pedido | `400` RN-01, RN-05, RN-06, RN-07 (con `item`); `403` RN-09 (comercio inactivo); `409` RN-04 (ya hay un pedido para esa fecha) |
| GET | `pedidos/{id}/` | A, O, C (solo los suyos) | Ver un pedido con ítems e historial | `404` (inexistente, o ajeno para C, RN-12) |
| PUT | `pedidos/{id}/items/` | A, O, C (solo los suyos) | Modificar los productos del pedido | `400` RN-01, RN-05, RN-06, RN-07 (con `item`); `403` RN-09; `404`; `409` RN-03 (pasó el corte o ya no está CONFIRMADO) |
| POST | `pedidos/{id}/cancelar/` | A, O, C (solo los suyos) | Cancelar | `400` RN-11 (A sin motivo después del corte); `403` RN-11 (O después del corte o en preparación: solo cancela A); `404`; `409` RN-03 (C después del corte o en preparación), RN-10 (estado final) |
| POST | `pedidos/{id}/estado/` | A, O | Avanzar el estado | `400` RN-10 (para cancelar se usa `cancelar/`); `404`; `409` RN-10 (transición no permitida, con `estado_actual` y `permitidos`) |
| POST | `pedidos/estado-masivo/` | A, O | Avanzar varios pedidos (todo o nada) | `400`; `409` RN-10 (con `pedidos`) |
| GET | `pedidos/proxima-entrega/` | A, O, C | Próxima fecha de entrega y corte de un comercio | `400` (A y O sin `cliente`), `403` RN-09 |

### Panel

| Método | Endpoint | Roles | Qué hace | Errores |
|---|---|---|---|---|
| GET | `pedidos/panel/` | A, O | Panel del día: indicadores, pedidos y comercios que no pidieron. Sin `fecha`, el próximo reparto | `400` (filtros) |
| GET | `pedidos/consolidado/` | A, O | Consolidado de armado por producto (RN-13) | `400` (filtros) |

### Fuera de `/api/v1/`

| Ruta | Qué es |
|---|---|
| `/api/schema/` | Esquema OpenAPI 3 (YAML; `?format=json` para JSON) |
| `/api/docs/` | Swagger UI |
| `/api/redoc/` | Redoc |
| `/admin/` | Admin de Django (exige un usuario staff) |

## Errores

| Status | Cuándo | Formato |
|---|---|---|
| 400 | Datos inválidos | `{"campo": ["mensaje", …]}` |
| 400 | Una regla de negocio rechaza los datos | `{"codigo": "RN-06", "detalle": "…", "item": 376}` |
| 401 | Sin access, o inválido o vencido; login o refresh fallidos | `{"detail": "…"}` |
| 403 | El rol no tiene permiso, o el `Origin` no es confiable (login, refresh y logout) | `{"detail": "…"}` |
| 403 | Una regla impide la acción (por ejemplo, RN-09: comercio inactivo; RN-11: cancelar después del corte sin ser ADMIN) | `{"codigo": "RN-09", "detalle": "…"}` |
| 404 | No existe, o es de otro comercio (RN-12: no se revela que existe) | `{"detail": "…"}` |
| 409 | Conflicto con el estado actual (RN-03, RN-04, RN-09, RN-10, RN-15) | `{"codigo": "RN-10", "detalle": "…", …}` |
| 429 | Demasiados intentos de login, o demasiadas llamadas a `health/db/` | `{"detail": "… Probá de nuevo en N minutos."}` (o segundos) + `Retry-After` |
| 503 | `health/db/` no llega a la base | `{"detail": "…"}` |

En los errores con código:

- `codigo` es la regla (RN-01 a RN-15). La única excepción es `VINCULO_CLIENTE`, al crear
  o editar un usuario cuyo rol y comercio no cuadran (un CLIENTE sin comercio, o un ADMIN
  u OPERADOR con uno).
- `detalle` es un mensaje en castellano listo para mostrar.
- `item` aparece si el problema es de un ítem del pedido, con el id de su producto.
- Algunas reglas agregan campos: RN-10 agrega `estado_actual` y `permitidos` y, en el
  cambio masivo, `pedidos`.

Las reglas completas están en [reglas-de-negocio.md](reglas-de-negocio.md). El formato lo
arma `core/exceptions.py` a partir de `ReglaDeNegocioError`, `ConflictoError` (409) y
`AccesoDenegadoError` (403).

## Convenciones

- **Listados paginados:** `?page=2` y `?page_size=` (20 por defecto, hasta 100). Responden
  `{"count", "next", "previous", "results"}`. Zonas, categorías y listas de precios no se
  paginan, porque son pocas.
- **Montos:** texto con dos decimales (`"46800.00"`). Los calcula siempre el servidor
  (RN-08): un precio o total que mande el cliente se ignora.
- **Fechas:** ISO 8601. Las horas van con la zona de Córdoba (`-03:00`), que es la
  referencia del corte (RN-02).
