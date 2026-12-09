# Deploy

Guía paso a paso para publicar Preventa con los planes gratis de **Supabase** (base de
datos), **Render** (API) y **Vercel** (frontend), con **UptimeRobot** para que nada se
duerma. Está pensada para alguien que nunca desplegó: seguila en orden.

## Qué quedó en producción

| Pieza | Dónde | Detalle |
|---|---|---|
| Frontend | <https://preventa-eight.vercel.app> | Proyecto de Vercel con *Root Directory* `frontend`. Es el `<FRONT>` de esta guía. |
| API | <https://preventa-api.onrender.com> | Servicio `preventa-api` de Render (plan Free, región `virginia`), creado desde [`render.yaml`](../render.yaml). Es el `<API>` de esta guía. |
| Base de datos | Supabase (plan Free, región East US / North Virginia) | PostgreSQL por el **Session pooler** (`…pooler.supabase.com:5432`), con SSL obligatorio. Misma zona que Render (`virginia`). |
| Monitor | UptimeRobot | Monitor HTTP(s) cada 5 minutos a <https://preventa-api.onrender.com/api/v1/health/db/>, en estado *Up*. |
| Documentación de la API | <https://preventa-api.onrender.com/api/docs/> (Swagger) y <https://preventa-api.onrender.com/api/redoc/> (Redoc) | Se abren en Render, no en Vercel (ver «Problemas comunes»). |

- `CSRF_TRUSTED_ORIGINS` en Render: `https://preventa-eight.vercel.app`.
- El rewrite de `/api/(.*)` en [`frontend/vercel.json`](../frontend/vercel.json) apunta a
  `https://preventa-api.onrender.com/api/$1`.
- Un push a `main` despliega las dos partes (ver «Actualizar»).

Si volvés a desplegar desde cero en otras cuentas, las URLs van a ser otras: seguí la guía
con tus propios `<FRONT>` y `<API>`.

## Cómo queda armado

```
                    ┌──────────── Vercel (frontend) ────────────┐
Navegador ──https──>│ /*      → la app de React (frontend/dist) │
                    │ /api/*  → proxy (rewrite de vercel.json) ─┼──https──┐
                    └───────────────────────────────────────────┘         │
                                                                          ▼
UptimeRobot ──https, cada 5 min──> /api/v1/health/db/ ──>  Render (API Django + gunicorn)
Render (health check) ───────────> /api/v1/health/    ──>          │
                                                                    │ SSL, Session pooler
                                                                    ▼
                                                          Supabase (PostgreSQL)
```

- El navegador solo habla con Vercel. Vercel reenvía `/api/*` a Render, así que la API
  queda **en el mismo origen** que el frontend. Por eso la cookie del refresh es
  `SameSite=Lax`, no hace falta CORS y la sesión anda en Safari. Ver
  [seguridad.md](seguridad.md).
- La API se conecta a Supabase por el **Session pooler** (puerto 5432), con SSL
  obligatorio. La conexión directa de Supabase es solo IPv6 y Render sale por IPv4.
- **Los planes gratis se duermen.** Render apaga la API después de 15 minutos sin
  pedidos, y Supabase pausa la base después de 7 días con poca actividad. UptimeRobot
  llama cada 5 minutos a `/api/v1/health/db/`, que hace una consulta mínima a la base.
  Así la API no se duerme y la base registra actividad.
- **Hay dos chequeos de vida, a propósito:**

  | Endpoint | Lo usa | Toca la base | Límite de pedidos |
  |---|---|---|---|
  | `GET /api/v1/health/` | Health check de Render | No | No |
  | `GET /api/v1/health/db/` | UptimeRobot | Sí, una consulta mínima, sin datos | 6 por minuto por IP y 30 por minuto en total |

  El de Render no toca la base. Si la base tarda o está pausada, Render no reinicia una
  API que funciona.

### Qué archivo hace qué

| Archivo | Para qué |
|---|---|
| [`render.yaml`](../render.yaml) | Blueprint de Render: el servicio, los comandos, el health check y las variables (sin valores secretos). |
| [`backend/build.sh`](../backend/build.sh) | Build de Render: instala dependencias, `collectstatic`, `migrate`, `createcachetable` y `check --deploy`. |
| [`backend/gunicorn.conf.py`](../backend/gunicorn.conf.py) | Puerto, workers y log de acceso de gunicorn (incluye `X-Forwarded-For`). |
| [`backend/config/settings/prod.py`](../backend/config/settings/prod.py) | Settings de producción: https, SSL de la base, WhiteNoise, cookies, proxies. |
| [`frontend/vercel.json`](../frontend/vercel.json) | Proxy de `/api/*` a Render, fallback de la SPA y headers de seguridad. |
| [`frontend/.env.production`](../frontend/.env.production) | `VITE_API_URL=/api/v1` para el build: la API va por el proxy. |

**En el repo no hay secretos.** `SECRET_KEY`, la cadena de la base y la contraseña de la
demo se cargan a mano y nunca se commitean. Un test
([`test_deploy.py`](../backend/core/tests/test_deploy.py)) falla si aparece un `.env` en
el repo o si `render.yaml` tiene un valor secreto.

## Antes de empezar

- Cuentas en [GitHub](https://github.com) (con el repo subido), [Supabase](https://supabase.com),
  [Render](https://render.com), [Vercel](https://vercel.com) y
  [UptimeRobot](https://uptimerobot.com). Las cuatro últimas se pueden crear con la
  cuenta de GitHub.
- El backend instalado en tu máquina (`backend/.venv`, ver el README), porque los datos
  de demostración se cargan desde ahí. El plan gratis de Render no tiene Shell.
- Un gestor de contraseñas (o un archivo fuera del repo) para guardar la contraseña de la
  base y la de la demo.

**Orden:** Supabase → Render → Vercel → volver a Render → datos de demo → UptimeRobot →
verificar. Render necesita la URL de Vercel y Vercel necesita la de Render. Por eso
primero elegís el nombre del proyecto de Vercel y después confirmás las dos URLs.

**Elegí ya el nombre del proyecto de Vercel.** De él sale la URL del frontend:
`https://<nombre>.vercel.app`. Por ejemplo, `preventa-tiago` da
`https://preventa-tiago.vercel.app`. Abrí esa URL en el navegador: si responde «404: NOT
FOUND» de Vercel, el nombre está libre. Anotala; en este documento es `<FRONT>`. En la
instalación actual es `https://preventa-eight.vercel.app`.

## 1. Base de datos en Supabase

1. En [supabase.com/dashboard](https://supabase.com/dashboard), **New project**.
2. Completá:
   - **Name:** `preventa`.
   - **Database password:** tocá *Generate a password* y **guardala**: después no se
     puede ver, solo cambiar. Conviene que tenga solo letras y números. Con caracteres
     como `@ : / # ? %`, hay que codificarlos en la URL (ver «Problemas comunes»).
   - **Region:** *East US (North Virginia)*. Tiene que ser la misma zona que Render
     (`virginia` en `render.yaml`). Cada pedido hace varias consultas, y con la base en
     otra región cada una suma latencia.
   - **Plan:** Free.
   - Si pregunta qué conexiones vas a usar, elegí **solo la cadena de conexión** (*Only
     Connection String*), **sin Data API**. Ver el recuadro de abajo.
3. **Create new project** y esperá un par de minutos a que termine.
4. Tocá **Connect**, arriba en la página del proyecto, y elegí **Session pooler**.
   - No uses *Direct connection*: es solo IPv6 y Render no llega.
   - No uses *Transaction pooler* (puerto 6543): no admite los prepared statements que
     usa psycopg. La API se niega a arrancar con ese puerto.
5. Copiá la URI. Tiene esta forma:

   ```
   postgresql://postgres.<ref-del-proyecto>:[YOUR-PASSWORD]@aws-0-us-east-1.pooler.supabase.com:5432/postgres
   ```

   Reemplazá `[YOUR-PASSWORD]` (con los corchetes) por la contraseña del paso 2. Esta
   cadena es tu `DATABASE_URL`, y es un **secreto**: tiene la contraseña de la base. No
   la pegues en el repo, en un issue ni en el chat.

   No hace falta agregar `?sslmode=require`: la API siempre exige SSL (`prod.py`), diga
   lo que diga la URL.

> **Data API de Supabase apagada.** Supabase puede publicar las tablas del esquema
> `public` como una API REST propia (la *Data API*). Ahí es donde Django crea sus tablas,
> incluida la de usuarios con los hashes de las contraseñas. Preventa no usa esa API: todo
> pasa por Django. Si no la desactivaste al crear el proyecto, apagala en **Project
> Settings → Data API**. El *Security Advisor* del dashboard avisa si quedan tablas
> expuestas.

## 2. API en Render

1. En [dashboard.render.com](https://dashboard.render.com), **New → Blueprint**.
2. Conectá GitHub y elegí el repo `Preventa`. Render lee [`render.yaml`](../render.yaml)
   y muestra el servicio `preventa-api`, en el plan Free.
3. Te pide las variables marcadas con `sync: false`:

   | Variable | Valor | ¿Secreta? |
   |---|---|---|
   | `SECRET_KEY` | Una clave nueva, generada como se explica abajo. Firma los JWT y la sesión del admin. Nunca la de desarrollo. | **Sí** |
   | `DATABASE_URL` | La URI del Session pooler, con la contraseña (paso 1.5). | **Sí** |
   | `CSRF_TRUSTED_ORIGINS` | `<FRONT>`, con `https://` y sin barra final. Por ejemplo, `https://preventa-tiago.vercel.app`. | No |

   Para `SECRET_KEY`, generá la clave en tu máquina y pegá lo que imprime:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

   Son 86 caracteres. No uses el `generateValue` de Render: genera una clave de menos de
   50 caracteres, `check --deploy` avisa `security.W009` y el build falla (ver «Problemas
   comunes»). Guardala en un gestor de contraseñas: si la cambiás, se cierran todas las
   sesiones.

   Las demás las define el Blueprint:

   | Variable | Valor | Para qué |
   |---|---|---|
   | `DJANGO_SETTINGS_MODULE` | `config.settings.prod` | Settings de producción. |
   | `PYTHON_VERSION` | `3.12.16` | La misma versión menor que el CI. Render exige `x.y.z` completa. |
   | `CORS_ALLOWED_ORIGINS` | vacía | Con el proxy de Vercel no hay pedidos entre orígenes. |
   | `NUM_PROXIES` | `2` | Vercel y Render. De acá sale la IP del cliente para el límite del login (ver el paso 7). |
   | `JWT_REFRESH_COOKIE_SAMESITE` | `Lax` | Cookie del refresh del mismo sitio, gracias al proxy. |
   | `WEB_CONCURRENCY` | `2` | Workers de gunicorn. Con 512 MB entran dos. |

   No hacen falta:

   - `ALLOWED_HOSTS`: la API toma su dominio de `RENDER_EXTERNAL_HOSTNAME`, que define
     Render. Cargala solo si agregás un dominio propio.
   - `DEBUG`: producción lo fuerza a `False`.
   - `DEMO_PASSWORD`: la demo se carga desde tu máquina (paso 5).
   - Opcionales: `CONN_MAX_AGE` (`60` segundos por defecto; `0` cierra la conexión
     después de cada pedido).

4. **Apply**. Render crea el servicio y corre [`build.sh`](../backend/build.sh). En
   **Logs** se ven los pasos:

   ```
   ==> Instalando dependencias
   ==> Juntando los archivos estáticos (admin de Django y DRF)
   ==> Aplicando las migraciones
   ==> Creando la tabla del cache (contadores de los límites de pedidos)
   ==> Revisando la configuración de producción
   System check identified no issues (1 silenced).
   ```

   Después arranca `gunicorn config.wsgi` y Render llama a `/api/v1/health/` hasta que
   responde 200. Ahí el servicio queda **Live**. El primer deploy tarda unos minutos.

5. **Copiá la URL del servicio**, arriba a la izquierda. Por ejemplo,
   `https://preventa-api.onrender.com`. Si ese nombre estaba tomado, Render agrega un
   sufijo (`preventa-api-x1y2.onrender.com`). En este documento es `<API>`.
6. Probá: `curl https://<API>/api/v1/health/` responde `{"status":"ok"}`, y
   `curl https://<API>/api/v1/health/db/` responde `{"status":"ok","base":"ok"}`.

Qué esperar del plan gratis:

- **Se duerme** después de 15 minutos sin pedidos, y el primer pedido después tarda
  cerca de un minuto. UptimeRobot (paso 6) lo evita.
- **750 horas por mes** por cuenta: alcanzan para **un** servicio despierto todo el mes
  (31 × 24 = 744). No crees otro servicio gratis en la misma cuenta.
- **No hay Shell ni pre-deploy command.** Por eso las migraciones están en `build.sh` y
  los comandos de una sola vez se corren desde tu máquina (paso 5).

## 3. Frontend en Vercel

1. **Cargá la URL de Render en `frontend/vercel.json`.** Es el primer rewrite, el de
   `/api/(.*)`:

   ```json
   {
     "source": "/api/(.*)",
     "destination": "https://preventa-api.onrender.com/api/$1"
   }
   ```

   Si tu `<API>` es otra, cambiá solo el dominio: tiene que quedar `https://<API>/api/$1`,
   sin barra extra. No uses `/api/:path*`: no matchea las URLs con barra final, que son
   todas las de la API (ver «Problemas comunes»). Vercel no admite variables de entorno en los rewrites, por eso la URL
   va en el archivo. Corré `npm test` en `frontend/`: `vercel.test.ts` verifica el formato.
   Commiteá y pusheá el cambio a `main`.
2. En [vercel.com/new](https://vercel.com/new), importá el repo `Preventa`.
3. Configurá:
   - **Project Name:** el nombre que elegiste al principio (de él sale `<FRONT>`).
   - **Root Directory:** `frontend` (tocá *Edit*). Es lo más importante: sin esto,
     Vercel no encuentra la app.
   - **Framework Preset:** Vite. Lo detecta solo. Build `npm run build` y output `dist`,
     los valores por defecto.
   - **Environment Variables:** ninguna. `VITE_API_URL=/api/v1` ya está en
     `frontend/.env.production`. La versión de Node sale de `engines` en `package.json`
     (22, la misma del CI).
4. **Deploy**. Al terminar, Vercel muestra la URL de producción. Tiene que ser `<FRONT>`.

`vercel.json` también define el fallback de la SPA: cualquier ruta que no sea un archivo
del build (por ejemplo, `/pedidos/42`) devuelve `index.html` y la resuelve React Router.
Además define los headers de seguridad (CSP, HSTS y demás).

## 4. Volver a Render: el origen del frontend

Si la URL de producción de Vercel no es exactamente la que cargaste en
`CSRF_TRUSTED_ORIGINS`, corregila: en Render, el servicio → **Environment** → editá
`CSRF_TRUSTED_ORIGINS` → **Save, rebuild, and deploy**. Si no coinciden, el login
responde 403: la API solo acepta login, refresh y logout desde ese origen.

Los deploys de *preview* de Vercel (uno por PR, con otra URL) no pueden iniciar sesión,
por esa misma regla. Es lo esperado.

## 5. Datos de demostración (`seed_demo`)

Se corre **una vez, desde tu máquina**, contra la base de Supabase. El plan gratis de
Render no tiene Shell. Detalle de qué carga en [demo.md](demo.md).

Antes de pegar los comandos:

- **Los comandos son de bash.** Si tu terminal usa zsh (la de macOS, por ejemplo), corré
  primero `bash` solo, en su propia línea, y recién después pegá el resto. En zsh,
  `read -p` no muestra el mensaje y falla.
- **Cada `read` va solo, en su línea.** Pegá hasta el primer `read`, Enter, escribí el
  valor y recién después pegá lo que sigue. Si pegás todo junto, el `read` se traga la
  línea siguiente como si fuera el valor: `DATABASE_URL` queda con el texto del otro
  comando y el seed falla, o la contraseña de la demo queda mal.

```bash
cd backend
source .venv/bin/activate

export DJANGO_SETTINGS_MODULE=config.settings.prod
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export ALLOWED_HOSTS=localhost
export CSRF_TRUSTED_ORIGINS='<FRONT>'

# Sin dejar los secretos en el historial: pegalos cuando los pide (no se ven). Es bash.
read -rsp 'DATABASE_URL (Session pooler): ' DATABASE_URL && export DATABASE_URL && echo
read -rsp 'Contraseña de la demo: ' DEMO_PASSWORD && export DEMO_PASSWORD && echo

python manage.py seed_demo
```

- `SECRET_KEY` y `ALLOWED_HOSTS` acá son descartables: los settings de producción los
  exigen para arrancar, pero `seed_demo` no los usa.
- La contraseña de la demo es la de los cuatro usuarios de [demo.md](demo.md). Tiene que
  pasar los validadores de Django (8 caracteres o más, no común, no solo números).
- Para tener pedidos con las fechas del día (antes de mostrar la demo):
  `python manage.py seed_demo --reset --forzar`.
- Si querés entrar al admin de Django (`https://<API>/admin/`), creá un superusuario en
  la misma terminal: `python manage.py createsuperuser`.
- Al terminar, cerrá la terminal o corré `unset DATABASE_URL DEMO_PASSWORD SECRET_KEY`.

**Si te olvidaste la contraseña de la demo**, no hace falta volver a correr el seed.
Con las mismas variables de arriba (sin `DEMO_PASSWORD`), cambiala usuario por usuario.
Cada comando pide la contraseña nueva dos veces, así que van de a uno:

```bash
python manage.py changepassword admin@preventa-demo.example
python manage.py changepassword operador@preventa-demo.example
python manage.py changepassword cliente.centro@preventa-demo.example
python manage.py changepassword cliente.norte@preventa-demo.example
```

Usá la misma en los cuatro, para que siga valiendo lo de [demo.md](demo.md).

> Cuidado: con esas variables, cualquier `manage.py` que corras en esa terminal actúa
> sobre la base de producción.

## 6. UptimeRobot

1. En [uptimerobot.com](https://uptimerobot.com), **New monitor**.
2. Completá:
   - **Monitor type:** HTTP(s).
   - **URL:** `https://<API>/api/v1/health/db/`. Va directo a Render: es el mismo
     endpoint que por Vercel, con un salto menos.
   - **Monitoring interval:** 5 minutes, el mínimo del plan gratis.
   - **Alert contacts:** tu email. Te avisa si la API o la base dejan de responder.
3. **Create monitor**. En unos minutos tiene que quedar *Up*.

Por qué alcanza:

- Cada 5 minutos, Render recibe un pedido y no se duerme: el límite es 15 minutos.
- Cada llamada hace una consulta a la base, unas 288 por día. Supabase pausa los
  proyectos con poca actividad en 7 días, y unos pocos pedidos por día ya cuentan.
- El endpoint tiene su propio límite de pedidos (6 por minuto por IP y 30 en total).
  UptimeRobot queda muy por debajo, y nadie puede usarlo para cargar la base.
- Si la base no responde, devuelve **503**, UptimeRobot marca el monitor como *Down* y te
  manda un email.

## 7. Verificar todo

Reemplazá `<API>` y `<FRONT>` por tus URLs.

**Health y proxy**

```bash
curl -s https://<API>/api/v1/health/       # {"status":"ok"}
curl -s https://<API>/api/v1/health/db/    # {"status":"ok","base":"ok"}
curl -s <FRONT>/api/v1/health/              # {"status":"ok"}: el proxy de Vercel anda
curl -s <FRONT>/pedidos/1 | head -c 100     # el HTML de la app: anda el fallback de la SPA
```

**Login y cookie**

1. Abrí `<FRONT>` e iniciá sesión con `admin@preventa-demo.example` y la contraseña de la
   demo.
2. DevTools → **Application** (Chrome) o **Storage** (Firefox) → **Cookies** → `<FRONT>`.
   La cookie `refresh_token` tiene que estar con **HttpOnly** ✓, **Secure** ✓,
   **SameSite** `Lax` y **Path** `/api/v1/auth/`.
3. Recargá la página: seguís adentro, porque la sesión se renueva con la cookie. Probalo
   también en Safari.
4. En **Local Storage** no hay tokens, solo el carrito.

**Headers y CSP**

```bash
curl -sI <FRONT>/ | grep -i -E 'content-security|strict-transport|x-frame|x-content-type'
```

Tienen que aparecer los cuatro. Con la app abierta, en la consola de DevTools no tiene
que haber errores `Refused to ... because it violates the Content Security Policy`.

**Defensa por origen**

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Origin: https://otro.example' \
  <FRONT>/api/v1/auth/refresh/    # 403
```

**IP real en los logs y `NUM_PROXIES`**

El límite del login cuenta los intentos por IP del cliente. Esa IP se toma de
`X-Forwarded-For`, contando `NUM_PROXIES` posiciones desde el final. Para verificar que
sea la tuya y no la de Vercel:

1. Averiguá tu IP pública: `curl -s https://api.ipify.org`.
2. Iniciá sesión en `<FRONT>` (por el proxy).
3. En Render → **Logs**, buscá la línea del login. Gunicorn la escribe así:

   ```
   [03/Dec/2026:15:20:01 +0000] "POST /api/v1/auth/login/ HTTP/1.1" 200 412B 180ms xff="181.x.x.x, 76.76.21.x"
   ```

4. Contá desde el final de `xff`: la IP en la posición `NUM_PROXIES` (con 2, la
   anteúltima) tiene que ser la tuya.
   - Si es la tuya, no cambies nada.
   - Si en esa posición hay una IP de Vercel (hay más IPs de las que esperabas), subí
     `NUM_PROXIES`.
   - Si hay menos IPs, bajalo. Por ejemplo, si `xff` tiene una sola IP y es la tuya,
     `NUM_PROXIES=1`.

   Se cambia en Render → **Environment**.
5. Probá el límite: el undécimo intento de login con el mismo email en una hora da
   **429** con el tiempo de espera. Cuentan todos los intentos, buenos y malos (10 por
   hora por email y 20 por minuto por IP).

**Admin de Django y documentación**

- `https://<API>/admin/` muestra el login del admin **con estilos**: WhiteNoise sirve los
  estáticos.
- `https://<API>/api/docs/` (Swagger) y `https://<API>/api/redoc/`. En producción:
  <https://preventa-api.onrender.com/api/docs/> y
  <https://preventa-api.onrender.com/api/redoc/>. Se abren desde la URL de Render: por el
  proxy de Vercel quedan en blanco (ver «Problemas comunes» y
  [seguridad.md](seguridad.md)).

**UptimeRobot**

- El monitor figura *Up*, y en Render → **Logs** aparece un `GET /api/v1/health/db/` cada
  5 minutos.

## Si Supabase pausa el proyecto

Pasa si UptimeRobot dejó de llamar (monitor pausado o borrado) y la base estuvo 7 días con
poca actividad. Antes, Supabase avisa por email.

**Síntomas:** `/api/v1/health/db/` responde **503**, UptimeRobot avisa *Down* y el login
falla. `/api/v1/health/` sigue en 200, porque la API anda. En Render → **Logs** aparece
`El chequeo de la base falló` con un error de conexión.

**Qué hacer:**

1. En el dashboard de Supabase, abrí el proyecto y tocá **Resume project** (o *Restore*).
   Tarda unos minutos.
2. No cambies nada en Render: la cadena de conexión es la misma, y la API se reconecta
   sola (`CONN_HEALTH_CHECKS`).
3. Verificá `curl https://<API>/api/v1/health/db/` → `{"status":"ok","base":"ok"}`.
4. Revisá que el monitor de UptimeRobot esté activo, para que no vuelva a pasar.

Un proyecto pausado se puede restaurar desde el dashboard durante un tiempo limitado.
Según la documentación de Supabase, hoy es un año. Los datos no se pierden al pausar.

## Problemas comunes

| Síntoma | Causa y solución |
|---|---|
| El build falla con `Falta CSRF_TRUSTED_ORIGINS` | La variable está vacía en Render. Cargá `<FRONT>`. |
| El build falla en `check --deploy` con `security.W009` (*Your SECRET_KEY has less than 50 characters...*) | `SECRET_KEY` es demasiado corta. Pasa si se generó con `generateValue` de Render, que da menos de 50 caracteres. En Render → **Environment**, reemplazala por la salida de `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` y volvé a desplegar. |
| El build falla con `DATABASE_URL usa el puerto 6543` | Copiaste el *Transaction pooler*. Usá la URI del **Session pooler** (5432). |
| `server does not support SSL` o `Network is unreachable` | La URL no es la del pooler. Tiene que ser `...pooler.supabase.com:5432`, no `db.<ref>.supabase.co`. |
| `password authentication failed` | La contraseña está mal, o tiene caracteres especiales sin codificar: `@` → `%40`, `:` → `%3A`, `/` → `%2F`, `#` → `%23`, `?` → `%3F`, `%` → `%25`. Lo más simple es cambiarla en Supabase (Project Settings → Database → *Reset database password*) por una solo con letras y números y actualizar `DATABASE_URL`. |
| `Max client connections reached` o `too many clients` | El pooler del plan gratis admite pocas conexiones. Cada worker tiene una, más las de tu máquina si corrés `manage.py`. Bajá `WEB_CONCURRENCY` a `1` o poné `CONN_MAX_AGE=0`. |
| El deploy queda en *Deploying* y falla el health check | Mirá los logs. Si dice `DisallowedHost`, agregaste un dominio propio: sumalo a `ALLOWED_HOSTS`. |
| El frontend carga, pero todo pedido a la API da 404 o error de red | El `destination` de `vercel.json` no es la URL de Render, o falta el push. |
| `POST /api/v1/auth/login/` da 405, y `<FRONT>/api/v1/health/` devuelve el HTML de la app en vez de JSON | El rewrite de la API no matchea las URLs con barra final: la petición cae en el fallback de la SPA y Vercel responde `index.html`, que no acepta POST. Pasa con `"source": "/api/:path*"`. Usá `"source": "/api/(.*)"` con `"destination": "https://<API>/api/$1"`, que conserva la barra. Se prueba con `curl -si -X POST <FRONT>/api/v1/auth/login/`: tiene que responder JSON de la API (400 o 401), no 405. |
| El login da 403 | `CSRF_TRUSTED_ORIGINS` no coincide exactamente con la URL del frontend (protocolo, sin barra final). En un deploy de preview es lo esperado. |
| El admin se ve sin estilos | Falló `collectstatic`: revisá el log del build. |
| El primer pedido del día tarda un minuto | La API estaba dormida. Revisá que el monitor de UptimeRobot esté activo. |
| `<FRONT>/api/docs/` (o `/api/redoc/`) queda en blanco | Es lo esperado. El proxy de Vercel devuelve la página de Swagger UI que arma Django, pero con la CSP de `vercel.json` (`script-src 'self'`). Esa CSP bloquea los scripts de Swagger UI, que vienen del CDN (`cdn.jsdelivr.net`), y el script inline que la inicializa. En la consola aparece `Refused to load the script … because it violates the Content Security Policy`. No aflojes la CSP de la app por esto: la documentación se abre en Render, <https://preventa-api.onrender.com/api/docs/> (Swagger) y <https://preventa-api.onrender.com/api/redoc/> (Redoc). |

## Actualizar

- Un push a `main` despliega solo las dos partes. Render corre `build.sh` (con las
  migraciones nuevas) y, si el build o el health check fallan, deja la versión anterior.
  Vercel publica el nuevo build.
- Si cambia la URL de Render, actualizá `frontend/vercel.json`. Si cambia la de Vercel
  (por ejemplo, con un dominio propio), actualizá `CSRF_TRUSTED_ORIGINS` en Render.

## Probar los settings de producción en tu máquina

Sirve para probar un cambio de `prod.py`, `build.sh` o gunicorn sin desplegar. La base
local de `docker-compose.yml` no tiene SSL y producción lo exige, así que se usa un
Postgres temporal con SSL:

```bash
docker run -d --rm --name preventa_ssl -p 5434:5432 \
  -e POSTGRES_USER=preventa -e POSTGRES_PASSWORD=prueba -e POSTGRES_DB=preventa \
  postgres:16 -c ssl=on \
  -c ssl_cert_file=/etc/ssl/certs/ssl-cert-snakeoil.pem \
  -c ssl_key_file=/etc/ssl/private/ssl-cert-snakeoil.key

cd backend && source .venv/bin/activate
export DJANGO_SETTINGS_MODULE=config.settings.prod
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export ALLOWED_HOSTS=localhost CSRF_TRUSTED_ORIGINS=https://front.prueba.example
export DATABASE_URL=postgres://preventa:prueba@localhost:5434/preventa PORT=8001

bash build.sh          # collectstatic, migrate, createcachetable, check --deploy
gunicorn config.wsgi   # en otra terminal, con las mismas variables
```

Con `DEBUG=False` y la redirección a https, las pruebas simulan el header que agrega
Render:

```bash
H='X-Forwarded-Proto: https'
curl -s http://localhost:8001/api/v1/health/                  # 200 (exento de la redirección)
curl -s -H "$H" http://localhost:8001/api/v1/health/db/       # {"status":"ok","base":"ok"}
curl -s -o /dev/null -w '%{http_code}\n' -H "$H" http://localhost:8001/admin/login/   # 200
```

Para terminar: `docker stop preventa_ssl` y `rm -rf backend/staticfiles`.
