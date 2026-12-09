# Modelo de datos

Doce tablas propias en cuatro apps de Django (`usuarios`, `clientes`, `catalogo` y
`pedidos`), sobre PostgreSQL. Este documento refleja los modelos (`apps/*/models.py`) y
sus migraciones: `python manage.py makemigrations --check` no detecta cambios pendientes.

## Diagrama entidad-relación

Convenciones del diagrama:

- `PK` clave primaria, `FK` clave foránea, `UK` único. Entre comillas, la restricción o
  la aclaración del campo.
- Los `CHECK` y los únicos compuestos o parciales, que Mermaid no puede marcar con una
  clave, van en el comentario del campo y se detallan en
  [Restricciones de la base](#restricciones-de-la-base).
- Todas las FK son `ON DELETE PROTECT`, salvo las marcadas `CASCADE`.
- `creado_en` y `actualizado_en` están en todas las tablas menos `CONTADOR_PEDIDOS`. Se
  muestran solo en `USUARIO` para no repetirlos.

```mermaid
erDiagram
    USUARIO {
        bigint id PK
        varchar email UK "único sin distinguir mayúsculas, guardado en minúsculas"
        varchar password "hash"
        varchar nombre
        varchar rol "ADMIN, OPERADOR o CLIENTE"
        bigint cliente_id FK "nulo salvo rol CLIENTE (CHECK)"
        boolean is_active "baja lógica (RN-09)"
        boolean is_staff
        boolean is_superuser
        timestamptz last_login
        timestamptz date_joined
        timestamptz creado_en
        timestamptz actualizado_en
    }
    ZONA {
        bigint id PK
        varchar nombre UK "único sin distinguir mayúsculas"
        smallint_array dias_reparto "0 a 5 (lunes a sábado), al menos uno (CHECK)"
        time hora_corte
        decimal monto_minimo "12,2 - mayor o igual a 0 (CHECK)"
        boolean activo
    }
    CLIENTE {
        bigint id PK
        varchar razon_social
        varchar nombre_fantasia
        varchar cuit UK "XX-XXXXXXXX-X"
        varchar direccion
        varchar localidad
        varchar telefono
        bigint zona_id FK
        bigint lista_precios_id FK
        boolean activo
    }
    CATEGORIA {
        bigint id PK
        varchar nombre UK "único sin distinguir mayúsculas"
        boolean activo
    }
    PRODUCTO {
        bigint id PK
        varchar codigo UK "único sin distinguir mayúsculas"
        varchar nombre
        varchar presentacion "ej. Bulto x10"
        integer stock_disponible "mayor o igual a 0 (CHECK)"
        bigint categoria_id FK
        boolean activo
    }
    LISTA_PRECIOS {
        bigint id PK
        varchar nombre UK "único sin distinguir mayúsculas"
        boolean activo
    }
    PRECIO {
        bigint id PK
        bigint lista_id FK "CASCADE; único con producto_id"
        bigint producto_id FK "único con lista_id"
        decimal precio "12,2 - mayor a 0 (CHECK)"
    }
    PEDIDO {
        bigint id PK
        varchar numero UK "como A-1001 (CHECK)"
        bigint cliente_id FK "único con fecha_entrega si no está CANCELADO"
        bigint zona_id FK "copia de la zona del cliente al confirmar"
        bigint creado_por_id FK
        date fecha_entrega
        varchar estado "uno de los seis estados (CHECK)"
        decimal total "12,2 - mayor o igual a 0 (CHECK)"
        text observaciones
    }
    ITEM_PEDIDO {
        bigint id PK
        bigint pedido_id FK "CASCADE; único con producto_id"
        bigint producto_id FK "único con pedido_id"
        smallint cantidad "1 a 999 (CHECK)"
        decimal precio_unitario "12,2 - copia al confirmar, mayor a 0 (CHECK)"
        decimal subtotal "12,2 - igual a cantidad por precio_unitario (CHECK)"
    }
    HISTORIAL_ESTADO {
        bigint id PK
        bigint pedido_id FK "CASCADE"
        varchar estado_anterior "nulo solo en el alta"
        varchar estado_nuevo "transición permitida (CHECK)"
        bigint usuario_id FK
        timestamptz fecha
        text motivo
    }
    MODIFICACION_PEDIDO {
        bigint id PK
        bigint pedido_id FK "CASCADE"
        bigint usuario_id FK
        timestamptz fecha
        decimal total_anterior "12,2 - mayor o igual a 0 (CHECK)"
        decimal total_nuevo "12,2 - mayor o igual a 0 (CHECK)"
        jsonb cambios "producto, nombre, antes, despues"
    }
    CONTADOR_PEDIDOS {
        bigint id PK
        varchar prefijo UK "solo mayúsculas (CHECK)"
        integer ultimo "último número usado"
    }

    ZONA ||--o{ CLIENTE : "agrupa"
    LISTA_PRECIOS ||--o{ CLIENTE : "se asigna a"
    CLIENTE |o--o{ USUARIO : "tiene usuarios"
    CATEGORIA ||--o{ PRODUCTO : "agrupa"
    LISTA_PRECIOS ||--o{ PRECIO : "contiene"
    PRODUCTO ||--o{ PRECIO : "tiene precio en"
    CLIENTE ||--o{ PEDIDO : "hace"
    ZONA ||--o{ PEDIDO : "reparte"
    USUARIO ||--o{ PEDIDO : "crea"
    PEDIDO ||--o{ ITEM_PEDIDO : "tiene"
    PRODUCTO ||--o{ ITEM_PEDIDO : "aparece en"
    PEDIDO ||--o{ HISTORIAL_ESTADO : "registra"
    USUARIO ||--o{ HISTORIAL_ESTADO : "cambia"
    PEDIDO ||--o{ MODIFICACION_PEDIDO : "registra"
    USUARIO ||--o{ MODIFICACION_PEDIDO : "modifica"
```

`CONTADOR_PEDIDOS` no tiene relaciones: guarda el último número usado por prefijo (RN-14).
`USUARIO` además tiene las tablas intermedias de grupos y permisos de Django
(`usuarios_usuario_groups` y `usuarios_usuario_user_permissions`), que Preventa no usa:
los permisos van por `rol`.

## Entidades

| Entidad | App | Campos principales | Relaciones y restricciones |
|---|---|---|---|
| Usuario | usuarios | email (único sin distinguir mayúsculas, se usa para el login), nombre, rol (ADMIN, OPERADOR, CLIENTE), `is_active` | Extiende `AbstractUser`, sin `username`, `first_name` ni `last_name`. FK opcional a Cliente: obligatoria si el rol es CLIENTE y nula en los demás (CHECK) |
| Zona | clientes | nombre (único sin distinguir mayúsculas), días de reparto (lunes a sábado), hora de corte, monto mínimo de pedido, activo | Tiene muchos clientes y muchos pedidos |
| Cliente | clientes | razón social, nombre de fantasía, CUIT (único, normalizado `XX-XXXXXXXX-X`), dirección, localidad, teléfono, activo | FK a Zona y a ListaPrecios. Un cliente puede tener varios usuarios |
| Categoría | catalogo | nombre (único sin distinguir mayúsculas), activo | Tiene muchos productos |
| Producto | catalogo | código (único sin distinguir mayúsculas), nombre, presentación (ej. "Bulto x10"), stock disponible (entero ≥ 0), activo | FK a Categoría |
| ListaPrecios | catalogo | nombre (único sin distinguir mayúsculas, ej. "Minorista"), activo | Una lista se asigna a muchos clientes |
| Precio | catalogo | precio (decimal, > 0) | FK a ListaPrecios (`CASCADE`) y a Producto. Único por par (lista, producto). Sin baja lógica: quitar un producto de una lista borra la fila |
| Pedido | pedidos | número (único, ej. A-1042), fecha de entrega, estado, total, observaciones | FK a Cliente, a Zona (copia al confirmar) y a Usuario (`creado_por`). Un solo pedido no cancelado por cliente y fecha |
| ItemPedido | pedidos | cantidad (entero de 1 a 999), precio unitario (copiado al confirmar), subtotal | FK a Pedido (`CASCADE`) y a Producto. Único por par (pedido, producto) |
| HistorialEstado | pedidos | estado anterior (nulo en el alta), estado nuevo, fecha y hora, motivo (opcional) | FK a Pedido (`CASCADE`) y a Usuario. Solo transiciones del diagrama de estados |
| ModificacionPedido | pedidos | fecha y hora, total anterior, total nuevo, cambios (por producto: cantidad antes y después) | FK a Pedido (`CASCADE`) y a Usuario. Una fila por cada modificación de ítems que cambia algo (HU-12) |
| ContadorPedidos | pedidos | prefijo (único, ej. `A`), último número | Sin relaciones. Se bloquea con `select_for_update` al numerar (RN-14) |

Campos comunes (de `core/models.py`):

- `TimeStampedModel`: `creado_en` y `actualizado_en`. Lo usan todas las tablas menos
  ContadorPedidos.
- `SoftDeleteModel`: agrega `activo` (baja lógica, RN-09). Lo usan Zona, Cliente,
  Categoría, Producto y ListaPrecios. En Usuario el indicador es el `is_active` de Django,
  expuesto también como la propiedad `activo`.
- Pedido, ItemPedido, HistorialEstado, ModificacionPedido y Precio no tienen baja lógica:
  un pedido que no sigue se cancela y queda en el historial.

## Restricciones de la base

Son el respaldo de las reglas que aplican los servicios: si algo se saltea `services.py`
(SQL directo, un bug), la base lo rechaza igual.

| Tabla | Restricción | Tipo | Qué exige |
|---|---|---|---|
| Usuario | `usuario_email_unico_sin_mayusculas` | UNIQUE sobre `lower(email)` | Un email por usuario, sin distinguir mayúsculas |
| Usuario | `usuario_cliente_solo_y_siempre_con_comercio` | CHECK | Rol CLIENTE con `cliente` no nulo; los demás roles con `cliente` nulo |
| Zona | `zona_nombre_unico_sin_mayusculas` | UNIQUE sobre `lower(nombre)` | Nombre único |
| Zona | `zona_con_al_menos_un_dia_de_reparto` | CHECK | `dias_reparto` no vacío |
| Zona | `zona_dias_de_lunes_a_sabado` | CHECK | `dias_reparto` contenido en {0…5} |
| Zona | `zona_monto_minimo_no_negativo` | CHECK | `monto_minimo >= 0` |
| Cliente | `cuit` | UNIQUE | Un cliente por CUIT |
| Categoría | `categoria_nombre_unico_sin_mayusculas` | UNIQUE sobre `lower(nombre)` | Nombre único |
| Producto | `producto_codigo_unico_sin_mayusculas` | UNIQUE sobre `lower(codigo)` | Código único |
| Producto | `producto_stock_no_negativo` | CHECK | `stock_disponible >= 0` |
| ListaPrecios | `lista_precios_nombre_unico_sin_mayusculas` | UNIQUE sobre `lower(nombre)` | Nombre único |
| Precio | `precio_unico_por_lista_y_producto` | UNIQUE (`lista`, `producto`) | Un precio por producto en cada lista |
| Precio | `precio_mayor_a_cero` | CHECK | `precio > 0` |
| Pedido | `numero` | UNIQUE | Numeración sin repetidos (RN-14) |
| Pedido | `pedido_numero_con_prefijo` | CHECK | `numero` con la forma `^[A-Z]+-[0-9]+$` |
| Pedido | `pedido_estado_valido` | CHECK | `estado` es uno de los seis estados |
| Pedido | `pedido_total_no_negativo` | CHECK | `total >= 0` |
| Pedido | `pedido_uno_activo_por_cliente_y_fecha` | UNIQUE parcial (`cliente`, `fecha_entrega`) donde `estado <> 'CANCELADO'` | Un pedido no cancelado por cliente y fecha (RN-04) |
| ItemPedido | `item_producto_unico_por_pedido` | UNIQUE (`pedido`, `producto`) | Un producto una sola vez por pedido (RN-07) |
| ItemPedido | `item_cantidad_entre_1_y_999` | CHECK | `1 <= cantidad <= 999` (RN-07) |
| ItemPedido | `item_precio_unitario_mayor_a_cero` | CHECK | `precio_unitario > 0` |
| ItemPedido | `item_subtotal_igual_cantidad_por_precio` | CHECK | `subtotal = cantidad * precio_unitario` (RN-08) |
| HistorialEstado | `historial_transicion_permitida` | CHECK | Alta (`estado_anterior` nulo → CONFIRMADO) o una transición del diagrama (RN-10) |
| ModificacionPedido | `modificacion_totales_no_negativos` | CHECK | `total_anterior >= 0` y `total_nuevo >= 0` |
| ContadorPedidos | `prefijo` | UNIQUE | Un contador por prefijo |
| ContadorPedidos | `contador_prefijo_en_mayusculas` | CHECK | `prefijo` con la forma `^[A-Z]+$` |

Transiciones que acepta `historial_transicion_permitida` (las mismas que `TRANSICIONES`
en `apps/pedidos/models.py`):

| Desde | Hacia |
|---|---|
| (alta) | CONFIRMADO |
| CONFIRMADO | EN_PREPARACION, CANCELADO |
| EN_PREPARACION | DESPACHADO, CANCELADO |
| DESPACHADO | ENTREGADO, NO_ENTREGADO |

ENTREGADO, NO_ENTREGADO y CANCELADO son finales.

## Índices

- `pedido_fecha_estado_idx` en `Pedido(fecha_entrega, estado)`: el filtro del panel del día.
- Django crea un índice por cada FK. Entre ellos están `Pedido(cliente_id)` y
  `Cliente(zona_id)`, que usan el listado de pedidos y el panel.
- Cada `UNIQUE` crea su propio índice (por ejemplo, el de `lower(email)` sirve al login).

## Decisiones de diseño

- Montos en `DecimalField(max_digits=12, decimal_places=2)`, nunca `float`.
- Precio unitario y zona se copian en el pedido al confirmar, para que un cambio posterior
  no altere pedidos ya hechos (RN-05).
- Nada se borra físicamente si tiene pedidos asociados: las FK hacia Cliente, Zona,
  Producto y Usuario son `PROTECT`, y las entidades se desactivan (RN-09). Las únicas
  `CASCADE` son las que cuelgan de un pedido o de una lista (ítems, historial,
  modificaciones y precios).
- Unicidad sin distinguir mayúsculas en emails, nombres y códigos, con índices sobre
  `lower(...)`: "Bebidas" y "bebidas" son la misma categoría.
- Los emails se guardan en minúsculas (`UsuarioManager.normalize_email` y `Usuario.save`).
- `dias_reparto` usa los valores de `date.weekday()` de Python (lunes = 0), así el cálculo
  del próximo reparto (RN-02) compara directo con la fecha.
- La numeración de pedidos usa una fila por prefijo en ContadorPedidos, bloqueada dentro
  de la transacción del pedido: dos confirmaciones simultáneas nunca toman el mismo número
  y, si la transacción se revierte, no quedan huecos (RN-14).
