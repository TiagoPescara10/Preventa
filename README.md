# Preventa

Práctica Profesionalizante II — Proyecto Integrador de Software · 2026 · Tiago Pescara

> *Los pedidos de tu almacén, directo a la distribuidora.*

[![Backend](https://github.com/TiagoPescara10/Preventa/actions/workflows/backend.yml/badge.svg)](https://github.com/TiagoPescara10/Preventa/actions/workflows/backend.yml)
[![Frontend](https://github.com/TiagoPescara10/Preventa/actions/workflows/frontend.yml/badge.svg)](https://github.com/TiagoPescara10/Preventa/actions/workflows/frontend.yml)
[![Auditoría de dependencias](https://github.com/TiagoPescara10/Preventa/actions/workflows/auditoria.yml/badge.svg)](https://github.com/TiagoPescara10/Preventa/actions/workflows/auditoria.yml)

**Preventa** es una plataforma web de toma de pedidos para una **distribuidora mayorista**
y los **almacenes** que le compran. Cada almacén entra a un catálogo con los precios de su
lista, arma el pedido y lo confirma antes del horario de corte de su zona. La distribuidora
ve los pedidos del día, avanza sus estados y obtiene el consolidado para armar el reparto.

Este repositorio es un monorepo con la **API REST** (Django + Django REST Framework) y la
**SPA** (React + TypeScript), cada una desplegada por su lado.

## Índice

- [Qué problema resuelve](#qué-problema-resuelve)
- [Demo en vivo](#demo-en-vivo)
- [Capturas](#capturas)
- [Stack](#stack)
- [Arquitectura](#arquitectura)
- [Estructura del monorepo](#estructura-del-monorepo)
- [Modelo de datos](#modelo-de-datos)
- [Reglas de negocio](#reglas-de-negocio)
- [Decisiones técnicas](#decisiones-técnicas)
- [API](#api)
- [Pruebas](#pruebas)
- [Seguridad](#seguridad)
- [Accesibilidad](#accesibilidad)
- [Instalación local](#instalación-local)
- [Variables de entorno](#variables-de-entorno)
- [Deploy](#deploy)
- [Metodología](#metodología)
- [Uso de IA](#uso-de-ia)
- [Autor](#autor)

## Qué problema resuelve

La distribuidora recibe pedidos por teléfono y WhatsApp, los transcribe a mano y arma el
reparto con errores: productos sin stock, precios desactualizados, pedidos que llegan
después del cierre y pedidos chicos que no conviene repartir.

Preventa ordena ese circuito para sus tres tipos de usuario:

| Rol | Quién es | Qué hace en Preventa |
|---|---|---|
| **Administrador** | El dueño o encargado de la distribuidora | Configura todo: usuarios, zonas de reparto con sus días, horario de corte y pedido mínimo, comercios, catálogo, stock y listas de precios. Ve y gestiona todos los pedidos |
| **Operador** | Empleado de depósito o administración | Ve el panel del día, avanza los estados (preparación, despacho, entrega), actualiza el stock, carga pedidos por teléfono a nombre de un comercio y saca el consolidado de armado |
| **Cliente** | El almacén | Ve el catálogo con los precios de su lista, arma el carrito, confirma el pedido y lo sigue; lo puede modificar o cancelar hasta el corte |

Las reglas que antes dependían de la memoria de alguien ahora las aplica el sistema: pedido
mínimo por zona, fecha de entrega según el horario de corte, stock reservado al confirmar,
precios según la lista del comercio y un solo pedido por comercio y fecha (ver
[Reglas de negocio](#reglas-de-negocio)).

## Demo en vivo

| | URL |
|---|---|
| **Aplicación** | <https://preventa-eight.vercel.app> |
| **API: Swagger UI** | <https://preventa-api.onrender.com/api/docs/> |
| **API: Redoc** | <https://preventa-api.onrender.com/api/redoc/> |

La API corre en el plan gratis de Render: si estuvo un rato sin uso, el primer pedido puede
tardar hasta un minuto. UptimeRobot la llama cada 5 minutos para que no se duerma.

### Usuarios de demo

Los cuatro usan la contraseña **`locoloco10`**.

| Rol | Email | Qué se puede mostrar |
|---|---|---|
| Administrador | `admin@preventa-demo.example` | Todo: ABM, panel, consolidado, cancelar pedidos en preparación con motivo |
| Operador | `operador@preventa-demo.example` | Panel del reparto, cambios de estado, consolidado de armado, pedidos por teléfono |
| Cliente | `cliente.centro@preventa-demo.example` | Almacén Don Aurelio (Zona Centro, lista Minorista) |
| Cliente | `cliente.norte@preventa-demo.example` | Autoservicio Los Tilos (Zona Norte, lista Mayorista) |

Los dos clientes son de comercios con zona y lista de precios distintas: ven precios,
mínimos y días de reparto diferentes. Los datos son de una distribuidora ficticia de
Córdoba: ningún nombre, CUIT ni dirección es real (ver [docs/demo.md](docs/demo.md)).

## Capturas

Tomadas contra el entorno local con los datos de `seed_demo`, en escritorio (1280 px) y
en celular (390 px).

### Login

| Escritorio | Celular |
|---|---|
| ![Login en escritorio](docs/capturas/01-login-escritorio.png) | ![Login en celular](docs/capturas/01-login-celular.png) |

### Catálogo del cliente

Los precios son los de la lista del comercio. El cliente ve si hay stock, no la cantidad.

| Escritorio | Celular |
|---|---|
| ![Catálogo en escritorio](docs/capturas/02-catalogo-escritorio.png) | ![Catálogo en celular](docs/capturas/02-catalogo-celular.png) |

### Carrito

Antes de confirmar, el carrito avisa la fecha de entrega, hasta cuándo se puede modificar y
cuánto falta para el pedido mínimo de la zona.

| Escritorio | Celular |
|---|---|
| ![Carrito en escritorio](docs/capturas/03-carrito-escritorio.png) | ![Carrito en celular](docs/capturas/03-carrito-celular.png) |

### Mis pedidos

| Escritorio | Celular |
|---|---|
| ![Mis pedidos en escritorio](docs/capturas/04-mis-pedidos-escritorio.png) | ![Mis pedidos en celular](docs/capturas/04-mis-pedidos-celular.png) |

### Panel del día (administrador)

Indicadores del próximo reparto, filtros por fecha y zona, y acciones de estado por pedido o
en lote.

| Escritorio | Celular |
|---|---|
| ![Panel en escritorio](docs/capturas/05-panel-escritorio.png) | ![Panel en celular](docs/capturas/05-panel-celular.png) |

### Consolidado de armado

Suma por producto de los pedidos a preparar, una hoja por zona y ordenada por categoría,
lista para imprimir (RN-13).

| Escritorio | Celular |
|---|---|
| ![Consolidado en escritorio](docs/capturas/06-consolidado-escritorio.png) | ![Consolidado en celular](docs/capturas/06-consolidado-celular.png) |

## Stack

| Capa | Herramienta | Uso |
|---|---|---|
| Backend | Python 3.12 · Django 5.2 · Django REST Framework 3.18 | API REST, ORM, admin |
| Autenticación | djangorestframework-simplejwt 5.5 | JWT: access en memoria (15 min) y refresh en cookie `HttpOnly` (7 días) con blacklist |
| Documentación de la API | drf-spectacular 0.30 | Esquema OpenAPI 3, Swagger UI y Redoc |
| Base de datos | PostgreSQL 16 | Docker en desarrollo, Supabase en producción |
| Servidor | gunicorn + WhiteNoise | API y archivos estáticos del admin en Render |
| Tests backend | pytest · pytest-django · factory-boy · coverage | Unitarios, de API, de concurrencia y de cantidad de consultas |
| Calidad backend | ruff · pip-audit | Lint, formato y dependencias sin vulnerabilidades conocidas |
| Frontend | React 19 · TypeScript 6 · Vite 8 · Tailwind CSS 4 | SPA |
| Datos en el frontend | TanStack Query 5 · axios · React Router 8 | Cache de consultas, cliente HTTP con refresh automático y rutas por rol |
| Formularios | React Hook Form 7 · Zod 4 | Validación en el cliente |
| Tests frontend | Vitest 5 · Testing Library · axe-core | Componentes, pantallas y accesibilidad |
| Calidad frontend | ESLint · Prettier · npm audit | Lint, formato y dependencias |
| CI | GitHub Actions | Lint, tests, build y auditoría en cada PR |
| Deploy | Vercel · Render · Supabase · UptimeRobot | Frontend, API, base y monitoreo |

## Arquitectura

El navegador solo habla con Vercel. Vercel sirve la SPA y reenvía `/api/*` a Render, así la
API queda en el mismo origen que el frontend: la cookie del refresh es `SameSite=Lax`, no
hace falta CORS y la sesión anda también en Safari.

Dentro de la API, cada app de Django separa sus responsabilidades en capas. Las vistas son
finas: validan permisos y delegan. Las reglas de negocio viven en `services.py`, las
consultas en `selectors.py`, y la base respalda las reglas con restricciones propias.

```mermaid
flowchart TB
    nav["Navegador<br/>(React + TanStack Query)"]
    subgraph vercel["Vercel"]
        spa["SPA: frontend/dist"]
        proxy["Rewrite /api/* → Render"]
    end
    subgraph render["Render: API Django"]
        urls["urls.py<br/>rutas /api/v1/"]
        views["views.py<br/>permisos por rol, delega"]
        ser["serializers.py<br/>valida formato y arma la salida"]
        serv["services.py<br/>reglas RN-xx en transacciones"]
        sel["selectors.py<br/>consultas de lectura por rol"]
        models["models.py<br/>restricciones de la base"]
    end
    db[("Supabase<br/>PostgreSQL 16")]
    up["UptimeRobot<br/>cada 5 min"]

    nav -- https --> spa
    nav -- "https /api/*" --> proxy
    proxy --> urls --> views
    views --> ser
    views -- "escritura" --> serv
    views -- "lectura" --> sel
    serv --> models
    sel --> models
    serv -. "ReglaDeNegocioError<br/>{codigo, detalle}" .-> views
    models -- "Session pooler, SSL" --> db
    up -- "/api/v1/health/db/" --> urls
```

| Capa | Archivo | Qué hace | Qué no hace |
|---|---|---|---|
| Vistas | `views.py` | Recibe la request, aplica los permisos por rol (`core/permissions.py`) y delega | No tiene lógica de negocio |
| Serializers | `serializers.py` | Valida formato y tipos de la entrada y arma la salida | No consulta reglas que dependen del estado de la base |
| Servicios | `services.py` | Aplica las reglas RN-xx dentro de transacciones, con bloqueos de filas (`select_for_update`) donde hay concurrencia | No arma respuestas HTTP: lanza `ReglaDeNegocioError` con su código |
| Selectores | `selectors.py` | Consultas de lectura reutilizables, filtradas por rol (RN-12) y sin N+1 | No modifica datos |
| Modelos | `models.py` | Estructura de datos y restricciones de la base (`CHECK`, `UNIQUE`), respaldo de las reglas | No tiene lógica de negocio |

Los errores de reglas salen siempre con el mismo formato, `{"codigo": "RN-xx", "detalle": "…"}`,
con 400, 403 o 409 (`core/exceptions.py`). El frontend repite algunas validaciones solo para
mejorar la experiencia: el backend es la fuente de verdad.

## Estructura del monorepo

```
preventa/
├── backend/                     API REST (Django + DRF) → Render
│   ├── config/                  settings por entorno (base, dev, test, prod), urls y api.md
│   ├── core/                    modelos abstractos, permisos, errores, throttles, health
│   ├── apps/
│   │   ├── usuarios/            usuario con login por email y rol, auth JWT
│   │   ├── clientes/            zonas de reparto y comercios
│   │   ├── catalogo/            categorías, productos, listas de precios y catálogo
│   │   └── pedidos/             pedidos, estados, panel, consolidado y seed_demo
│   ├── scripts/mutaciones.py    pruebas de mutación
│   ├── requirements/            base, dev y prod (versiones fijas)
│   ├── build.sh                 build de Render
│   └── gunicorn.conf.py
├── frontend/                    SPA (React + Vite) → Vercel
│   ├── src/
│   │   ├── api/                 cliente axios con refresh automático
│   │   ├── components/ui/       Modal, Campo, Paginacion, Pestanas, DialogoConfirmacion…
│   │   ├── features/            una carpeta por pantalla: auth, catalogo, carrito, pedidos,
│   │   │                        panel, clientes, zonas, productos, listasPrecios, usuarios
│   │   ├── routes/              rutas y navegación por rol
│   │   └── test/                helpers de test (axe-core)
│   └── vercel.json              proxy de /api, fallback de la SPA y headers de seguridad
├── docs/                        especificación, reglas, modelo de datos, API, deploy,
│   ├── capturas/                seguridad, accesibilidad, pruebas, demo y marca
│   └── decisiones/              ADRs
├── .github/                     workflows de CI y plantillas de issues y PRs
├── docker-compose.yml           PostgreSQL 16 para desarrollo
└── render.yaml                  Blueprint de Render
```

Cada app del backend tiene la misma forma: `models.py`, `serializers.py`, `services.py`,
`selectors.py`, `views.py`, `urls.py`, `permissions.py`, `esquema.py` (documentación de la
API), `admin.py` y `tests/`.

## Modelo de datos

Doce tablas en cuatro apps de Django. El diagrama entidad-relación en Mermaid, con cada
campo, clave foránea, `UNIQUE` y `CHECK`, está en [docs/modelo-datos.md](docs/modelo-datos.md).

| App | Modelos |
|---|---|
| `usuarios` | Usuario |
| `clientes` | Zona, Cliente |
| `catalogo` | Categoria, Producto, ListaPrecios, Precio |
| `pedidos` | Pedido, ItemPedido, HistorialEstado, ModificacionPedido, ContadorPedidos |

Decisiones principales:

- Montos en `DecimalField(12, 2)`, nunca `float`, y calculados siempre en el servidor.
- El precio unitario y la zona se copian en el pedido al confirmar: un cambio posterior no
  altera los pedidos ya hechos.
- Nada se borra: zonas, comercios, productos, listas y usuarios se desactivan (baja lógica).
- 26 restricciones en la base respaldan las reglas aunque alguien se saltee los servicios.

## Reglas de negocio

Cada regla tiene un código que se usa en issues, commits, nombres de tests (`test_rnXX_…`)
y en los errores de la API. El detalle, con ejemplos, está en
[docs/reglas-de-negocio.md](docs/reglas-de-negocio.md).

| Código | Regla | Dónde se aplica | Test que la cubre |
|---|---|---|---|
| RN-01 | El total del pedido tiene que llegar al mínimo de la zona | `pedidos/services.py`: `crear_pedido`, `modificar_pedido` | [`test_rn01_total_por_debajo_del_minimo_devuelve_400_con_el_faltante`](backend/apps/pedidos/tests/test_crear_pedido.py#L138) |
| RN-02 | La fecha de entrega es el próximo reparto cuyo corte (el día anterior a la hora de corte) no pasó | `pedidos/fechas.py` (funciones puras) | [`test_rn02_llega_al_corte_solo_si_es_anterior`](backend/apps/pedidos/tests/test_fechas.py#L120) |
| RN-03 | El cliente modifica o cancela solo pedidos CONFIRMADO y antes del corte | `pedidos/services.py`: `modificar_pedido`, `cancelar_pedido` | [`test_rn03_despues_del_corte_nadie_modifica`](backend/apps/pedidos/tests/test_modificar_cancelar.py#L177) |
| RN-04 | Un solo pedido no cancelado por comercio y fecha de entrega | `crear_pedido` con bloqueo del cliente + `UNIQUE` parcial en la base | [`test_rn04_segundo_pedido_misma_fecha_devuelve_409_con_el_numero`](backend/apps/pedidos/tests/test_crear_pedido.py#L195) |
| RN-05 | El comercio ve y paga los precios de su lista; el precio se copia al confirmar | `catalogo/services.py`: `lista_del_catalogo` · `crear_pedido` | [`test_rn05_el_precio_unitario_es_el_de_la_lista_del_cliente`](backend/apps/pedidos/tests/test_crear_pedido.py#L229) |
| RN-06 | No se pide más que el stock; se reserva al confirmar y se devuelve al cancelar | `pedidos/services.py` con `select_for_update` + `CHECK` de stock | [`test_rn06_dos_pedidos_simultaneos_por_las_ultimas_unidades`](backend/apps/pedidos/tests/test_crear_pedido.py#L613) |
| RN-07 | Cantidades enteras de 1 a 999, sin productos repetidos y con al menos un ítem | `pedidos/services.py` + `CHECK` y `UNIQUE` en `ItemPedido` | [`test_rn07_items_invalidos_devuelven_400_sin_cambiar_nada`](backend/apps/pedidos/tests/test_modificar_cancelar.py#L335) |
| RN-08 | Subtotales y total los calcula el servidor | `crear_pedido`, `modificar_pedido` + `CHECK` del subtotal | [`test_rn08_subtotal_es_cantidad_por_precio_y_total_la_suma`](backend/apps/pedidos/tests/test_crear_pedido.py#L355) |
| RN-09 | Baja lógica: nada se borra, y lo inactivo no se usa | `services.py` de cada app, `CHECK` de la base y admin con `activo` de solo lectura | [`test_rn09_desactivar_zona_con_clientes_activos_devuelve_409`](backend/apps/clientes/tests/test_api.py#L246) |
| RN-10 | El estado solo cambia por las transiciones permitidas y deja historial | `pedidos/services.py`: `cambiar_estado`, `cambiar_estado_masivo` + `CHECK` del historial | [`test_rn10_cada_transicion_invalida_da_409_y_no_cambia_nada`](backend/apps/pedidos/tests/test_cambiar_estado.py#L138) |
| RN-11 | Después del corte solo cancela el administrador, con motivo | `pedidos/services.py`: `cancelar_pedido` | [`test_rn11_despues_del_corte_el_admin_cancela_con_motivo`](backend/apps/pedidos/tests/test_modificar_cancelar.py#L547) |
| RN-12 | El cliente solo ve lo de su comercio; lo ajeno da 404 | `pedidos/selectors.py`: `pedidos_visibles` · `clientes/selectors.py`: `clientes_visibles_para` | [`test_rn12_get_de_un_pedido_de_otro_cliente_devuelve_404`](backend/apps/pedidos/tests/test_ver_pedidos.py#L94) |
| RN-13 | El consolidado suma por producto los pedidos CONFIRMADO y EN_PREPARACION | `pedidos/selectors.py`: `consolidado_de_armado` | [`test_rn13_ejemplo_dos_pedidos_con_2_y_4_bultos_de_yerba_dan_6`](backend/apps/pedidos/tests/test_consolidado.py#L103) |
| RN-14 | Numeración correlativa y única (A-1001, A-1002…) | `pedidos/services.py`: `siguiente_numero_pedido` con `ContadorPedidos` bloqueado | [`test_rn14_no_hay_duplicados_con_creaciones_concurrentes`](backend/apps/pedidos/tests/test_services.py#L54) |
| RN-15 | Un administrador no puede desactivarse ni quitarse el rol ADMIN | `usuarios/services.py`: `editar_usuario`, `desactivar_usuario` | [`test_rn15_admin_no_puede_quitarse_el_rol_admin_devuelve_409`](backend/apps/usuarios/tests/test_api.py#L714) |

## Decisiones técnicas

Las decisiones de arquitectura están registradas como ADRs en
[docs/decisiones/](docs/decisiones/):

| ADR | Decisión |
|---|---|
| [0001](docs/decisiones/0001-monorepo.md) | Monorepo con backend y frontend separados, cada uno con su CI |
| [0002](docs/decisiones/0002-capa-de-servicios.md) | Reglas de negocio en una capa de servicios, con selectores para las lecturas |

Otras decisiones, explicadas en su documento:

- **Proxy de Vercel en vez de CORS:** la API queda en el mismo origen que el frontend, con
  la cookie del refresh en `SameSite=Lax` ([docs/seguridad.md](docs/seguridad.md)).
- **Access token en memoria y refresh en cookie `HttpOnly`:** nada de tokens en
  `localStorage` ([docs/seguridad.md](docs/seguridad.md)).
- **Reglas respaldadas por la base:** `CHECK` y `UNIQUE` además de los servicios
  ([docs/modelo-datos.md](docs/modelo-datos.md)).
- **Fechas de reparto en funciones puras** (`pedidos/fechas.py`), probadas con particiones
  de equivalencia y valores límite ([docs/pruebas.md](docs/pruebas.md)).
- **Dos chequeos de vida:** uno liviano para Render y otro que toca la base para UptimeRobot
  ([docs/deploy.md](docs/deploy.md)).

## API

Todas las rutas están bajo `/api/v1/`: **58 operaciones en 44 rutas**, agrupadas en
Autenticación, Usuarios, Zonas, Clientes, Catálogo, Listas de precios, Pedidos, Panel y
Sistema. No hay `DELETE`: los recursos se desactivan.

- Documentación interactiva: [Swagger UI](https://preventa-api.onrender.com/api/docs/) y
  [Redoc](https://preventa-api.onrender.com/api/redoc/), con descripciones y ejemplos de
  request, respuesta y errores. Se abren en Render: a través de Vercel quedan en blanco por
  la CSP del frontend.
- Endpoints, roles que pueden usar cada uno y códigos de error:
  [docs/api.md](docs/api.md).

Para probar en Swagger: ejecutar `POST /api/v1/auth/login/` con un usuario de demo, copiar el
`access` y pegarlo en **Authorize** (sin la palabra `Bearer`).

```bash
curl -X POST https://preventa-api.onrender.com/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "cliente.centro@preventa-demo.example", "password": "locoloco10"}'

curl https://preventa-api.onrender.com/api/v1/pedidos/ -H "Authorization: Bearer <access>"
```

## Pruebas

**2122 tests:** 1520 en el backend y 602 en el frontend (44 archivos). Corren en el CI en
cada PR. La estrategia completa está en [docs/pruebas.md](docs/pruebas.md).

| App del backend | Tests |
|---|---|
| `usuarios` | 142 |
| `clientes` | 148 |
| `catalogo` | 212 |
| `pedidos` | 626 |
| `core` (permisos, esquema de la API, seguridad, deploy, health) | 392 |
| **Total** | **1520** |

Qué se prueba, además de cada regla:

- **Permisos:** [`test_matriz_permisos.py`](backend/core/tests/test_matriz_permisos.py)
  recorre cada endpoint con cada rol y sin sesión (250 casos). Falla si una ruta de
  `/api/v1/` no está en la matriz.
- **N+1:** tests que fijan la cantidad de consultas sin importar cuántos datos haya: el
  listado de pedidos hace 2, el detalle 4, y el panel y el consolidado 2 cada uno.
- **Concurrencia:** 9 tests con hilos reales y una barrera para que choquen a propósito:
  dos pedidos por las últimas unidades, dos pedidos del mismo comercio para la misma fecha,
  numeración sin duplicados, cambios de estado y cancelaciones simultáneas.
- **Accesibilidad:** 21 chequeos con axe-core en 7 archivos de tests del frontend
  (componentes compartidos, login, catálogo, carrito, detalle y panel).
- **Documentación de la API:** todo endpoint tiene resumen, descripción y ejemplos válidos, y
  el esquema se valida sin advertencias.

### Pruebas de mutación

Para comprobar que los tests detectan errores reales, `backend/scripts/mutaciones.py`
introduce a propósito un error por vez en el código de pedidos y corre los tests. Última
corrida completa, del 9 de diciembre de 2026, en 7 min 5 s:

| Grupo | Mutantes | Muertos | Sobrevivientes | Equivalentes | Puntaje |
|---|---|---|---|---|---|
| `servicios` (`crear_pedido`) | 20 | 20 | 0 | 0 | 100 % |
| `estados` (cambio de estado) | 14 | 14 | 0 | 0 | 100 % |
| `modificacion` (modificar y cancelar) | 22 | 22 | 0 | 0 | 100 % |
| `fechas` (RN-02) | 11 | 10 | 0 | 1 | 100 % |
| `panel` (panel del día) | 22 | 22 | 0 | 0 | 100 % |
| `consolidado` (RN-13) | 14 | 13 | 0 | 1 | 100 % |
| **Total** | **103** | **101** | **0** | **2** | **100 %** |

Puntaje: **100 % sin contar las equivalentes** y **98,1 % contándolas** (101 de 103). Las dos
equivalentes no cambian el comportamiento, así que ningún test puede detectarlas; están
explicadas en [docs/pruebas.md](docs/pruebas.md#última-corrida-completa).

### Cómo correrlos

```bash
# Backend (con la base levantada)
cd backend
pytest
coverage run -m pytest && coverage report
ruff check . && ruff format --check .
.venv/bin/python scripts/mutaciones.py      # pruebas de mutación, unos 7 min

# Frontend
cd frontend
npm run lint
npm run format:check
npm run test
npm run build
```

## Seguridad

La revisión se hizo con el [OWASP Top 10 (2025)](https://owasp.org/Top10/2025/) como guía.
Cada riesgo, con el código que lo mitiga y el test que lo cubre, está en
[docs/seguridad.md](docs/seguridad.md). En resumen:

- **Control de acceso:** autenticación obligatoria por defecto, permisos por rol en cada
  vista y recursos ajenos que responden 404 (RN-12).
- **Sesión:** access token de 15 minutos solo en memoria y refresh de 7 días en una cookie
  `HttpOnly`, `Secure` y `SameSite=Lax`, invalidado en el logout.
- **CSRF y fuerza bruta:** login, refresh y logout verifican el `Origin`; el login tiene
  límite de intentos por IP y por email (429).
- **Configuración:** `DEBUG=False` forzado en producción, https con HSTS, CSP y headers de
  seguridad en Vercel, SSL obligatorio hacia la base.
- **Cadena de suministro:** versiones fijas, `pip-audit` y `npm audit` en cada PR y una vez
  por semana.
- **Secretos:** ninguno en el repo; un test falla si aparece un `.env` o un valor secreto en
  `render.yaml`.

## Accesibilidad

La meta es WCAG 2.2 nivel AA. Se recorrieron 30 pantallas en 3 anchos (375, 768 y
1280 px) y 39 estados (modales, errores y pantallas vacías) con axe-core, más flujos
completos solo con teclado. Resultado: 0 violaciones de axe, sin scroll horizontal y
controles de al menos 44 px en celular. Además, axe-core corre en los tests del frontend en
cada PR. Detalle en [docs/accesibilidad.md](docs/accesibilidad.md).

## Instalación local

Requisitos: Python 3.12, Node.js 22 con npm, Docker con Docker Compose y Git.

```bash
# 1. Clonar
git clone https://github.com/TiagoPescara10/Preventa.git preventa
cd preventa

# 2. Base de datos (PostgreSQL 16 en Docker)
docker compose up -d db
# Si el puerto 5432 está ocupado: POSTGRES_PORT=5433 docker compose up -d db
# (y usar ese puerto en DATABASE_URL de backend/.env)

# 3. Backend
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements/dev.txt
cp .env.example .env          # completar SECRET_KEY y DEMO_PASSWORD
python manage.py migrate
python manage.py seed_demo    # datos de demo (opcional, ver docs/demo.md)
python manage.py runserver    # http://localhost:8000

# 4. Frontend (en otra terminal)
cd frontend
npm install
cp .env.example .env.local
npm run dev                   # http://localhost:5173

# 5. Hooks de pre-commit (una vez, desde la raíz)
pre-commit install
```

`seed_demo` carga zonas, listas de precios, 30 productos, 12 comercios, los 4 usuarios de
demo y pedidos en todos los estados. Con `--reset` vuelve a crear los datos de la demo con
las fechas de hoy.

## Variables de entorno

**`backend/.env`** (ver [`backend/.env.example`](backend/.env.example))

| Variable | Ejemplo | Descripción |
|---|---|---|
| `SECRET_KEY` | `una-clave-larga-y-aleatoria` | Clave secreta de Django. Firma los JWT |
| `DEBUG` | `True` | Solo en desarrollo. Producción lo fuerza a `False` |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hosts permitidos, separados por coma |
| `DATABASE_URL` | `postgres://preventa:preventa@localhost:5432/preventa` | Conexión a PostgreSQL |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | Orígenes del frontend, separados por coma. Vacía en producción |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:5173` | Orígenes que pueden usar login, refresh y logout |
| `JWT_REFRESH_COOKIE_SAMESITE` | `Lax` | Opcional. `None` solo si el frontend llama a la API entre sitios (exige https) |
| `DEMO_PASSWORD` | — | Contraseña de los usuarios de `seed_demo`. Sin valor, el comando no corre |
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` | Opcional. `config.settings.prod` en Render |

En producción se suman `NUM_PROXIES`, `WEB_CONCURRENCY` y `CONN_MAX_AGE` (ver
[docs/deploy.md](docs/deploy.md)).

**`frontend/.env.local`** (ver [`frontend/.env.example`](frontend/.env.example))

| Variable | Ejemplo | Descripción |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000/api/v1` | URL base de la API. En producción es `/api/v1`, por el proxy de Vercel |

Nunca se suben archivos `.env` con claves reales.

## Deploy

| Pieza | Servicio | URL |
|---|---|---|
| Frontend | Vercel | <https://preventa-eight.vercel.app> |
| API | Render (plan Free, Virginia) | <https://preventa-api.onrender.com> |
| Base de datos | Supabase (PostgreSQL, East US / North Virginia, Session pooler) | — |
| Monitoreo | UptimeRobot, cada 5 minutos | `/api/v1/health/db/` |

Un push a `main` despliega las dos partes: Render corre `build.sh` (dependencias,
migraciones y `check --deploy`) y Vercel publica el nuevo build. La guía paso a paso,
pensada para alguien que nunca desplegó, está en [docs/deploy.md](docs/deploy.md).

## Metodología

### Tablero y sprints

El trabajo se organizó en el tablero de GitHub Projects
[preventa-project](https://github.com/users/TiagoPescara10/projects/2), con las columnas
**Backlog → Por hacer → En curso → En revisión → Hecho**. Cada historia de usuario, tarea
técnica o bug es un issue con su plantilla y sus criterios de aceptación.

Los sprints son milestones de GitHub: 104 issues, 102 cerrados.

| Milestone | Issues cerrados | PRs | Estado |
|---|---|---|---|
| Sprint 0 · Setup | 11 | 5 | Cerrado |
| Sprint 1 · Autenticación | 15 | 10 | Cerrado |
| Sprint 2 · Zonas y clientes | 13 | 4 | Cerrado |
| Sprint 3 · Catálogo y precios | 15 | 6 | Cerrado |
| Sprint 4 · Pedidos | 18 | 7 | Cerrado |
| Sprint 5 · Gestión de pedidos | 21 | 8 | Cerrado |
| Sprint 6 · Cierre | 9 | 10 | En curso |

### Flujo de trabajo con Git

- **Ramas:** cada issue se hace en su rama, que sale de `main` y vuelve por PR:
  `feature/<nº>-<descripcion>`, `fix/…`, `docs/…`, `chore/…` y `test/…`. Por ejemplo,
  `feature/56-crear-pedido`.
- **Pull requests:** con `Closes #<nº>`, el checklist de autorrevisión de la plantilla y el
  CI en verde (lint, tests, build y auditoría de dependencias). Se mergean con *merge
  commit*, para conservar los commits de cada rama.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/es/), en castellano.
  Los 199 commits que no son de merge siguen el formato. Por ejemplo:
  - `feat(pedidos): comando seed_demo con datos de una distribuidora ficticia`
  - `fix(deploy): rewrite de /api con barra final hacia render`
  - `test(frontend): cubrir el sidebar fijo en escritorio`
- **Pre-commit:** ruff, ESLint, Prettier y detección de claves privadas antes de cada commit.

### Pull requests mergeados

50 PRs, del 27 de noviembre al 9 de diciembre de 2026.

#### Sprint 0 · Setup

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#90](https://github.com/TiagoPescara10/Preventa/pull/90) | `chore/3-docker-compose` | chore: agregar docker-compose con PostgreSQL 16 | 27/11 |
| [#100](https://github.com/TiagoPescara10/Preventa/pull/100) | `feature/4-backend-base` | feat(backend): base del proyecto django con usuarios, auth jwt y swagger | 27/11 |
| [#101](https://github.com/TiagoPescara10/Preventa/pull/101) | `feature/2-frontend-base` | feat(frontend): base de la spa con vite, react y tailwind | 27/11 |
| [#102](https://github.com/TiagoPescara10/Preventa/pull/102) | `chore/7-calidad-y-ci` | chore: agregar ci, pre-commit y plantillas de github | 27/11 |
| [#103](https://github.com/TiagoPescara10/Preventa/pull/103) | `docs/12-readme-y-adrs` | docs: readme, especificacion y decisiones de arquitectura | 27/11 |

#### Sprint 1 · Autenticación

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#104](https://github.com/TiagoPescara10/Preventa/pull/104) | `test/15-tests-autenticacion` | test(usuarios): tests de autenticacion y fixes de refresh y logout | 27/11 |
| [#106](https://github.com/TiagoPescara10/Preventa/pull/106) | `feature/24-api-usuarios` | feat(usuarios): api crud de usuarios para administrador | 27/11 |
| [#107](https://github.com/TiagoPescara10/Preventa/pull/107) | `fix/105-email-sin-mayusculas` | fix(usuarios): email unico sin distinguir mayusculas | 27/11 |
| [#108](https://github.com/TiagoPescara10/Preventa/pull/108) | `test/21-tests-permisos-por-rol` | test(core): matriz de permisos por rol y fix de usuarios inactivos | 27/11 |
| [#109](https://github.com/TiagoPescara10/Preventa/pull/109) | `feature/17-cliente-api-y-toasts` | feat(frontend): cliente api con refresh automatico y notificaciones | 28/11 |
| [#111](https://github.com/TiagoPescara10/Preventa/pull/111) | `chore/110-comentarios-en-espanol` | docs: unificar comentarios y docstrings en español | 28/11 |
| [#112](https://github.com/TiagoPescara10/Preventa/pull/112) | `feature/16-pantalla-login` | feat(auth): pantalla de login y estado de sesion | 28/11 |
| [#113](https://github.com/TiagoPescara10/Preventa/pull/113) | `feature/22-navegacion-por-rol` | feat(frontend): navegacion y rutas segun el rol | 28/11 |
| [#115](https://github.com/TiagoPescara10/Preventa/pull/115) | `chore/114-tests-en-carpetas` | refactor(frontend): mover tests a carpetas __tests__ | 28/11 |
| [#116](https://github.com/TiagoPescara10/Preventa/pull/116) | `feature/26-pantalla-usuarios` | feat(usuarios): pantalla de gestion de usuarios | 30/11 |

#### Sprint 2 · Zonas y clientes

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#117](https://github.com/TiagoPescara10/Preventa/pull/117) | `feature/28-zonas-backend` | feat(clientes): zonas de reparto en el backend | 30/11 |
| [#118](https://github.com/TiagoPescara10/Preventa/pull/118) | `feature/31-pantalla-zonas` | feat(zonas): pantalla de gestion de zonas | 30/11 |
| [#119](https://github.com/TiagoPescara10/Preventa/pull/119) | `feature/33-clientes-backend` | feat(clientes): clientes en el backend y vinculo con usuarios | 30/11 |
| [#120](https://github.com/TiagoPescara10/Preventa/pull/120) | `feature/37-pantalla-clientes` | feat(clientes): pantalla de clientes y comercio en usuarios | 30/11 |

#### Sprint 3 · Catálogo y precios

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#121](https://github.com/TiagoPescara10/Preventa/pull/121) | `feature/39-productos-backend` | feat(catalogo): categorias y productos en el backend | 30/11 |
| [#122](https://github.com/TiagoPescara10/Preventa/pull/122) | `feature/42-pantallas-productos` | feat(catalogo): pantalla de productos y categorias | 30/11 |
| [#123](https://github.com/TiagoPescara10/Preventa/pull/123) | `feature/44-listas-precios-backend` | feat(catalogo): listas de precios en el backend | 30/11 |
| [#124](https://github.com/TiagoPescara10/Preventa/pull/124) | `feature/47-pantalla-listas` | feat(catalogo): pantalla de listas de precios | 30/11 |
| [#125](https://github.com/TiagoPescara10/Preventa/pull/125) | `feature/49-catalogo-backend` | feat(catalogo): endpoint de catalogo con precios por lista | 30/11 |
| [#126](https://github.com/TiagoPescara10/Preventa/pull/126) | `feature/52-pantalla-catalogo` | feat(catalogo): pantalla del catalogo | 30/11 |

#### Sprint 4 · Pedidos

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#127](https://github.com/TiagoPescara10/Preventa/pull/127) | `feature/54-modelos-pedidos` | feat(pedidos): modelos de pedidos y numeracion correlativa | 01/12 |
| [#128](https://github.com/TiagoPescara10/Preventa/pull/128) | `feature/55-fecha-entrega` | feat(pedidos): fecha de entrega y horario de corte (rn-02) | 01/12 |
| [#129](https://github.com/TiagoPescara10/Preventa/pull/129) | `feature/56-crear-pedido` | feat(pedidos): crear pedido con todas sus reglas de negocio | 01/12 |
| [#130](https://github.com/TiagoPescara10/Preventa/pull/130) | `feature/64-listar-pedidos` | feat(pedidos): listado y detalle de pedidos | 01/12 |
| [#131](https://github.com/TiagoPescara10/Preventa/pull/131) | `feature/61-carrito` | feat(carrito): carrito y confirmacion del pedido | 01/12 |
| [#132](https://github.com/TiagoPescara10/Preventa/pull/132) | `feature/66-mis-pedidos` | feat(pedidos): mis pedidos y detalle del pedido | 01/12 |
| [#133](https://github.com/TiagoPescara10/Preventa/pull/133) | `feature/68-pedido-operador` | feat(pedidos): el operador carga pedidos a nombre de un cliente | 01/12 |

#### Sprint 5 · Gestión de pedidos

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#134](https://github.com/TiagoPescara10/Preventa/pull/134) | `feature/76-cambiar-estado` | feat(pedidos): avanzar el estado de los pedidos | 02/12 |
| [#135](https://github.com/TiagoPescara10/Preventa/pull/135) | `feature/72-modificar-cancelar` | feat(pedidos): modificar y cancelar pedidos | 02/12 |
| [#137](https://github.com/TiagoPescara10/Preventa/pull/137) | `chore/136-acelerar-mutaciones` | test: acelerar el script de mutation testing | 03/12 |
| [#138](https://github.com/TiagoPescara10/Preventa/pull/138) | `feature/84-panel-backend` | feat(pedidos): panel de pedidos del dia | 03/12 |
| [#139](https://github.com/TiagoPescara10/Preventa/pull/139) | `feature/88-consolidado-backend` | feat(pedidos): consolidado de armado | 03/12 |
| [#140](https://github.com/TiagoPescara10/Preventa/pull/140) | `feature/86-pantalla-panel` | feat(pedidos): panel del dia y acciones de estado | 03/12 |
| [#141](https://github.com/TiagoPescara10/Preventa/pull/141) | `feature/74-modificar-pedido-front` | feat(pedidos): modificar y cancelar pedidos desde el detalle | 03/12 |
| [#142](https://github.com/TiagoPescara10/Preventa/pull/142) | `feature/91-vista-consolidado` | feat(panel): consolidado de armado imprimible | 03/12 |

#### Sprint 6 · Cierre

| PR | Rama | Título | Mergeado |
|---|---|---|---|
| [#143](https://github.com/TiagoPescara10/Preventa/pull/143) | `feature/93-seed-demo` | feat(pedidos): datos de demo con seed_demo | 03/12 |
| [#144](https://github.com/TiagoPescara10/Preventa/pull/144) | `feature/94-seguridad` | feat: revision de seguridad para produccion | 03/12 |
| [#145](https://github.com/TiagoPescara10/Preventa/pull/145) | `feature/95-responsive-accesibilidad` | fix(frontend): revision de responsive y accesibilidad | 03/12 |
| [#146](https://github.com/TiagoPescara10/Preventa/pull/146) | `docs/96-swagger` | docs(api): swagger completo con descripciones y ejemplos | 03/12 |
| [#147](https://github.com/TiagoPescara10/Preventa/pull/147) | `chore/11-deploy` | chore(deploy): preparar el repo para render, supabase y vercel | 03/12 |
| [#149](https://github.com/TiagoPescara10/Preventa/pull/149) | `feature/148-logo-y-login` | feat(frontend): logo de preventa y login con la marca | 03/12 |
| [#150](https://github.com/TiagoPescara10/Preventa/pull/150) | `fix/11-rewrite-api-barra-final` | fix(deploy): rewrite de /api con barra final | 03/12 |
| [#151](https://github.com/TiagoPescara10/Preventa/pull/151) | `fix/11-secret-key-y-guia-seed` | fix(deploy): secret key manual en render y guia del seed | 03/12 |
| [#153](https://github.com/TiagoPescara10/Preventa/pull/153) | `fix/152-sidebar-fijo` | fix(frontend): sidebar fijo al scrollear | 03/12 |
| [#154](https://github.com/TiagoPescara10/Preventa/pull/154) | `docs/98-documentacion-final` | docs: documentacion final contra el codigo | 09/12 |

## Uso de IA

Usé Claude para analizar el mercado, definir el alcance, las reglas de negocio y la
especificación, y Claude Code para implementar bajo mi dirección, issue por issue. Yo definí
qué construir, revisé cada cambio, hice todos los commits y PRs y gestioné el tablero.

La calidad se controla con los [tests](#pruebas), la matriz de permisos y las mutaciones,
no con la confianza en la herramienta.

## Autor

| Integrante | GitHub | Participación |
|---|---|---|
| Tiago Pescara | [`TiagoPescara10`](https://github.com/TiagoPescara10) | Todo el proyecto: especificación, backend, frontend, pruebas, deploy y documentación |

---

Código propiedad de PB DevHouse. Sin licencia abierta.
