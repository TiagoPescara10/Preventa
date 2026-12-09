API REST de **Preventa**, para la toma de pedidos de una distribuidora mayorista. La
usan los comercios (CLIENTE), el depósito (OPERADOR) y la administración (ADMIN). Todas
las rutas están bajo `/api/v1/`.

## Cómo autenticarse

1. **Login:** `POST /api/v1/auth/login/` con `{"email", "password"}`. Responde
   `{"access", "usuario"}` y deja el *refresh token* en una cookie `httpOnly`
   (`refresh_token`, path `/api/v1/auth/`, 7 días).
2. **En cada pedido:** mandar el access en el header `Authorization: Bearer <access>`.
   El access dura **15 minutos**.
   - En esta página: botón **Authorize**, pegar solo el access (sin la palabra `Bearer`).
     Queda guardado aunque se recargue la página.
3. **Cuando vence** (401 con `token_not_valid`): `POST /api/v1/auth/refresh/`, sin body.
   El navegador manda la cookie solo y la respuesta trae un access nuevo.
4. **Logout:** `POST /api/v1/auth/logout/` invalida el refresh y borra la cookie.

El access nunca va en una cookie y el refresh nunca va en el body: el frontend guarda el
access solo en memoria. Login, refresh y logout rechazan con 403 los pedidos que vienen de
otro sitio (header `Origin`), como defensa contra CSRF. El login tiene un límite de
intentos: 20 por minuto por IP y 10 por hora por email (429).

## Roles

| Rol | Qué puede hacer |
|---|---|
| ADMIN | Todo: usuarios, zonas, clientes, productos, listas de precios, pedidos y panel. |
| OPERADOR | Ve todo lo que necesita para armar y repartir, actualiza stock, carga pedidos a nombre de un comercio y avanza estados. No hace ABM. |
| CLIENTE | Ve el catálogo con los precios de su lista, y crea, modifica y cancela los pedidos de **su** comercio (RN-12: un recurso ajeno responde 404). |

Cada endpoint dice quién puede usarlo. Si el rol no puede, responde 403.

## Errores

| Status | Cuándo | Formato |
|---|---|---|
| 400 | Datos inválidos | `{"campo": ["mensaje", …]}` |
| 400 | Una regla de negocio rechaza los datos | `{"codigo": "RN-06", "detalle": "…", "item": 376}` |
| 401 | Sin access, o inválido o vencido | `{"detail": "…"}` |
| 403 | El rol no tiene permiso | `{"detail": "…"}` |
| 403 | Una regla impide la acción (por ejemplo, RN-09: comercio inactivo) | `{"codigo": "RN-09", "detalle": "…"}` |
| 404 | No existe, o no es visible para este usuario (RN-12) | `{"detail": "…"}` |
| 409 | Conflicto con el estado actual (RN-03, RN-04, RN-09, RN-10, RN-15) | `{"codigo": "RN-10", "detalle": "…", …}` |
| 429 | Demasiados intentos de login | `{"detail": "… Probá de nuevo en N minutos."}` |

En los errores de reglas:

- `codigo` es la regla (RN-01 a RN-15). El único código que no es una regla es
  `VINCULO_CLIENTE`: al crear o editar un usuario cuyo rol y comercio no cuadran (un
  CLIENTE sin comercio, o un ADMIN u OPERADOR con uno);
- `detalle` es un mensaje en castellano listo para mostrar;
- `item` aparece si el problema es de un ítem del pedido, con el id de su producto;
- algunas reglas agregan campos: RN-10 agrega `estado_actual` y `permitidos` y, en el
  cambio masivo, `pedidos`.

Cada endpoint trae ejemplos de sus errores. Las reglas completas están en
[docs/reglas-de-negocio.md](https://github.com/TiagoPescara10/Preventa/blob/main/docs/reglas-de-negocio.md).

## Convenciones

- **Listados paginados:** `?page=2` y `?page_size=` (20 por defecto, hasta 100). Responden
  `{"count", "next", "previous", "results"}`. Zonas, categorías y listas de precios no se
  paginan, porque son pocas.
- **Montos:** texto con dos decimales (`"46800.00"`), para no perder precisión. Los
  calcula siempre el servidor (RN-08): un precio o total que mande el cliente se ignora.
- **Fechas:** ISO 8601. Las horas van con la zona de Córdoba (`-03:00`), que es la
  referencia del corte (RN-02).
- **Sin borrado:** nada se elimina; se desactiva con `POST …/desactivar/` (RN-09).
