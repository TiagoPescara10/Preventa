# Datos de demostración (`seed_demo`)

El comando `seed_demo` carga una distribuidora ficticia de Córdoba con datos creíbles para
mostrar el sistema: zonas, listas de precios, catálogo, comercios, usuarios de los tres
roles y pedidos en todos los estados. Todo es inventado: ningún nombre, CUIT, dirección ni
teléfono corresponde a una empresa o persona real, y los emails usan el dominio reservado
`.example`.

## Cómo se corre

Desde `backend/`, con la base migrada:

```bash
DEMO_PASSWORD='<contraseña de la demo>' python manage.py seed_demo
```

- **`DEMO_PASSWORD` es obligatoria.** Puede ir en el comando, como arriba, o en
  `backend/.env` (ver `backend/.env.example`). Es la contraseña de los cuatro usuarios demo. Si no
  está, o si no pasa las validaciones de contraseña de Django (largo mínimo, no demasiado
  común, no solo números), el comando falla sin crear nada. No hay ninguna contraseña fija
  en el código ni en este documento.
- **Es idempotente.** Correrlo de nuevo no duplica nada: lo que ya existe (por email, CUIT,
  código de producto o nombre) se deja como está, aunque se haya editado a mano. Los
  pedidos se crean solo si los comercios demo no tienen ninguno. La única excepción es la
  contraseña: a los usuarios demo que ya existen se les pone la de `DEMO_PASSWORD`, así que
  correrlo con otra contraseña sirve para cambiarla.
- **`--reset` borra solo los datos de la demo y los vuelve a crear.** Sirve para tener
  pedidos con las fechas de hoy (por ejemplo, antes de mostrar la demo). No toca nada que no
  sea de la demo. Si algún dato que no es de la demo usa uno de la demo (por ejemplo, un
  comercio real cargado en una zona demo), no borra nada y avisa.
- **Con `DEBUG=False` (producción), `--reset` exige además `--forzar`:**

  ```bash
  DEMO_PASSWORD='<contraseña>' python manage.py seed_demo --reset --forzar
  ```

En el deploy se corre una vez, desde tu máquina y contra la base de producción, porque el
plan gratis de Render no tiene Shell (ver [deploy.md](deploy.md#5-datos-de-demostración-seed_demo)).

## Usuarios demo

Los cuatro usan la contraseña de `DEMO_PASSWORD`.

| Rol | Email | Qué puede mostrar |
|---|---|---|
| Administrador | `admin@preventa-demo.example` | Todo: ABM, panel, consolidado, cancelar pedidos en preparación con motivo |
| Operador | `operador@preventa-demo.example` | Panel del reparto, cambios de estado, consolidado de armado, pedidos por teléfono |
| Cliente | `cliente.centro@preventa-demo.example` | Almacén Don Aurelio (Zona Centro, lista Minorista) |
| Cliente | `cliente.norte@preventa-demo.example` | Autoservicio Los Tilos (Zona Norte, lista Mayorista) |

Los dos clientes son de comercios con zona y lista de precios distintas: ven precios,
mínimos y días de reparto diferentes.

## Qué datos crea

**Zonas** (días de reparto distintos, hora de corte el día anterior y monto mínimo):

| Zona | Reparte | Corte | Mínimo |
|---|---|---|---|
| Zona Centro | lunes a sábado | 18:00 | $ 80.000 |
| Zona Norte | lunes, miércoles y viernes | 16:00 | $ 120.000 |
| Zona Sur | martes, jueves y sábado | 14:00 | $ 60.000 |

Como Centro reparte todos los días hábiles, cualquier fecha de reparto tiene pedidos de al
menos dos zonas.

**Listas de precios:** Minorista y Mayorista (alrededor de un 10 % más barata).

**Catálogo:** 6 categorías (Almacén, Bebidas, Limpieza, Perfumería, Golosinas y Lácteos) y
30 productos con códigos como `AL-101` o `BE-201`.

- Stock variado: 4 productos sin stock (arroz, gaseosa lima-limón, esponjas y pasta dental)
  y algunos con poco.
- Precios en las dos listas, salvo la soda (sin precio mayorista) y las papas fritas (sin
  precio minorista).

**Comercios:** 12, con CUIT válido, repartidos en las tres zonas y en las dos listas.
Kiosco La Parada (Zona Norte) está dado de baja: tiene pedidos viejos entregados, pero ya no
puede pedir.

**Pedidos:** alrededor de 80, creados y avanzados con los servicios reales (`crear_pedido`,
`modificar_pedido`, `cambiar_estado` y `cancelar_pedido`). Cumplen todas las reglas: mínimo
de la zona, corte, stock, un pedido por comercio y fecha, transiciones y motivos.

- **Repartos pasados (6 semanas):** casi todos entregados. Además hay dos no entregados con
  motivo, uno cancelado por el comercio antes del corte, uno cancelado por el administrador
  en preparación (con motivo), dos que quedaron despachados sin cerrar y varios modificados
  antes del corte. El historial muestra las fechas de esos repartos.
- **Próximo reparto:** cada comercio activo tiene un pedido. Los de las zonas que reparten
  en la fecha que muestra el panel sin filtros son para esa fecha. Así el panel y el
  consolidado de armado tienen datos de dos zonas apenas se entra. Hay pedidos
  confirmados, dos en preparación, uno modificado y uno cancelado.

Los números de pedido siguen el contador real (RN-14). Como el contador no vuelve atrás,
después de un `--reset` los números siguen desde el último.

## Datos reservados

Los emails `@preventa-demo.example`, los CUIT, los códigos de producto y los nombres de
zonas, listas y categorías de la demo están en `backend/apps/pedidos/demo.py` y quedan
reservados: `--reset` borra lo que los use. No hay que cargar datos reales con esos
nombres.
