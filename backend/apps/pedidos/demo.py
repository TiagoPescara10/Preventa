"""Datos de demostración (issue #93): una distribuidora ficticia de Córdoba con zonas,
listas de precios, catálogo, comercios, usuarios de los tres roles y pedidos en todos los
estados. Lo usa el comando `seed_demo`.

- Todo es inventado: nombres, CUIT, direcciones y teléfonos no corresponden a empresas ni
  personas reales. Los emails usan el dominio reservado `.example`.
- Zonas, listas, categorías, productos y comercios se crean con los servicios de cada app,
  y los pedidos con los de pedidos (crear_pedido, modificar_pedido, cambiar_estado y
  cancelar_pedido): cumplen todas las reglas (mínimo, corte, stock, un pedido por fecha,
  transiciones, motivos). Los pedidos de repartos pasados se crean con `momento` en el
  pasado, así el historial muestra fechas creíbles.
- Idempotente: lo que ya existe (por email, CUIT, código o nombre) no se vuelve a crear.
  Los pedidos se crean solo si los comercios demo no tienen ninguno; para regenerarlos
  con fechas actuales está `borrar()` (opción --reset del comando).
- Los identificadores de este archivo (emails, CUIT, códigos y nombres) quedan reservados
  para la demo: `borrar()` elimina lo que los use.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import ProtectedError, Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.catalogo.models import Categoria, ListaPrecios, Precio, Producto
from apps.catalogo.services import (
    crear_categoria,
    crear_lista_precios,
    crear_producto,
    guardar_precios,
)
from apps.clientes.models import Cliente, Zona
from apps.clientes.services import crear_cliente, crear_zona, desactivar_cliente
from apps.usuarios.models import Rol, Usuario
from apps.usuarios.services import crear_usuario

from .fechas import ZONA_HORARIA, corte_de, hoy_en_cordoba, proximo_reparto
from .models import EstadoPedido, Pedido
from .services import cambiar_estado, cancelar_pedido, crear_pedido, modificar_pedido

# --- datos ---------------------------------------------------------------------------

DOMINIO = "preventa-demo.example"

# (nombre, días de reparto [0 = lunes], hora de corte, monto mínimo).
# Centro reparte de lunes a sábado: cualquier día de reparto tiene al menos dos zonas.
ZONAS = [
    ("Zona Centro", [0, 1, 2, 3, 4, 5], time(18, 0), Decimal("80000")),
    ("Zona Norte", [0, 2, 4], time(16, 0), Decimal("120000")),
    ("Zona Sur", [1, 3, 5], time(14, 0), Decimal("60000")),
]

MINORISTA = "Minorista"
MAYORISTA = "Mayorista"
LISTAS = [MINORISTA, MAYORISTA]

# Por categoría: (código, nombre, presentación, stock, precio minorista, precio mayorista).
# Stock 0 = sin stock. Un precio None = el producto no está en esa lista.
CATALOGO = {
    "Almacén": [
        ("AL-101", "Yerba mate suave 1 kg", "Bulto x 10", 300, 41500, 37200),
        ("AL-102", "Azúcar común 1 kg", "Bulto x 10", 320, 14800, 13300),
        ("AL-103", "Fideos tirabuzón 500 g", "Caja x 20", 260, 22600, 20300),
        ("AL-104", "Arroz largo fino 1 kg", "Bulto x 10", 0, 19900, 17900),
        ("AL-105", "Aceite de girasol 1,5 L", "Caja x 12", 180, 46800, 42100),
        ("AL-106", "Harina 000 1 kg", "Bulto x 10", 280, 9800, 8800),
        ("AL-107", "Puré de tomate 520 g", "Caja x 24", 14, 25900, 23300),
    ],
    "Bebidas": [
        ("BE-201", "Agua mineral sin gas 2 L", "Pack x 6", 340, 7900, 7100),
        ("BE-202", "Gaseosa cola 2,25 L", "Pack x 6", 260, 19800, 17800),
        ("BE-203", "Gaseosa lima-limón 2,25 L", "Pack x 6", 0, 18600, 16700),
        ("BE-204", "Jugo de naranja 1 L", "Caja x 12", 150, 23400, 21000),
        ("BE-205", "Agua saborizada pomelo 1,5 L", "Pack x 6", 120, 10900, 9800),
        ("BE-206", "Soda en sifón 2 L", "Pack x 6", 90, 8700, None),
    ],
    "Limpieza": [
        ("LI-301", "Lavandina 1 L", "Caja x 12", 220, 13900, 12500),
        ("LI-302", "Detergente para vajilla 750 ml", "Caja x 12", 200, 21500, 19300),
        ("LI-303", "Jabón en polvo 800 g", "Caja x 10", 10, 32700, 29400),
        ("LI-304", "Limpiador de pisos lavanda 900 ml", "Caja x 12", 170, 18200, 16400),
        ("LI-305", "Esponja doble uso", "Bolsa x 24", 0, 11800, 10600),
        ("LI-306", "Bolsas de residuo 50 x 70 cm", "Caja x 20 rollos", 130, 27600, 24800),
    ],
    "Perfumería": [
        ("PE-401", "Papel higiénico doble hoja x 4 rollos", "Bolsón x 12", 150, 48900, 44000),
        ("PE-402", "Jabón de tocador 90 g", "Caja x 48", 90, 38400, 34500),
        ("PE-403", "Shampoo 400 ml", "Caja x 12", 70, 41200, 37100),
        ("PE-404", "Pasta dental 90 g", "Caja x 24", 0, 36500, 32800),
    ],
    "Golosinas": [
        ("GO-501", "Alfajor de chocolate triple", "Caja x 24", 200, 21600, 19400),
        ("GO-502", "Caramelos masticables surtidos", "Bolsa x 800 g", 160, 8900, 8000),
        ("GO-503", "Chicles de menta", "Caja x 20 sobres", 110, 12400, 11100),
        ("GO-504", "Papas fritas clásicas 150 g", "Caja x 12", 80, None, 15800),
    ],
    "Lácteos": [
        ("LA-601", "Leche entera larga vida 1 L", "Caja x 12", 320, 15600, 14000),
        ("LA-602", "Dulce de leche 400 g", "Caja x 12", 100, 27300, 24600),
        ("LA-603", "Queso rallado 150 g", "Caja x 20", 45, 39800, 35800),
    ],
}


@dataclass(frozen=True)
class DatosComercio:
    razon_social: str
    nombre_fantasia: str
    cuit: str
    direccion: str
    localidad: str
    telefono: str
    zona: str
    lista: str
    activo: bool = True


# CUIT con dígito verificador válido. El último comercio está dado de baja.
COMERCIOS = [
    DatosComercio("Aurelio Ferreyra", "Almacén Don Aurelio", "20-29647813-0",
                  "Av. Colón 1842", "Córdoba", "351 555-0142", "Zona Centro", MINORISTA),
    DatosComercio("Los Tilos Alimentos SRL", "Autoservicio Los Tilos", "30-71584260-9",
                  "Av. Rafael Núñez 4710", "Córdoba", "351 555-0178", "Zona Norte", MAYORISTA),
    DatosComercio("Marcela Quiroga", "Kiosco y Almacén El Trébol", "27-38456127-1",
                  "Bv. San Juan 655", "Córdoba", "351 555-0193", "Zona Centro", MINORISTA),
    DatosComercio("Despensa La Calandria SRL", "Despensa La Calandria", "30-71926354-9",
                  "Av. Sabattini 3120", "Córdoba", "351 555-0127", "Zona Sur", MINORISTA),
    DatosComercio("Comercial Mi Barrio SRL", "Autoservicio Mi Barrio", "30-72043185-4",
                  "Av. Goycoechea 880", "Villa Allende", "3543 55-0164", "Zona Norte", MAYORISTA),
    DatosComercio("Graciela Benítez", "Almacén Las Acacias", "27-34102958-4",
                  "Belgrano 412", "Alta Gracia", "3547 55-0151", "Zona Sur", MINORISTA),
    DatosComercio("El Portal Minimercado SRL", "Minimercado El Portal", "30-70883746-2",
                  "27 de Abril 1390", "Córdoba", "351 555-0116", "Zona Centro", MAYORISTA),
    DatosComercio("Julián Medina", "Despensa Los Hermanos", "20-41276539-8",
                  "San Martín 245", "Unquillo", "3543 55-0185", "Zona Norte", MINORISTA),
    DatosComercio("La Cañada Alimentos SRL", "Autoservicio La Cañada", "30-71230984-5",
                  "Marcelo T. de Alvear 960", "Córdoba", "351 555-0139", "Zona Centro", MINORISTA),
    DatosComercio("Elsa Carranza", "Almacén Doña Elsa", "27-26935418-1",
                  "Av. Malagueño 1520", "Córdoba", "351 555-0172", "Zona Sur", MAYORISTA),
    DatosComercio("Del Parque Comercial SA", "Supermercado Del Parque", "30-72518864-8",
                  "Av. del Libertador 330", "Alta Gracia", "3547 55-0108", "Zona Sur", MAYORISTA),
    DatosComercio("Ramiro Gutiérrez", "Kiosco La Parada", "20-33781462-0",
                  "Av. San Martín 3015", "Río Ceballos", "3543 55-0197", "Zona Norte",
                  MINORISTA, activo=False),
]  # fmt: skip


@dataclass(frozen=True)
class DatosUsuario:
    email: str
    nombre: str
    rol: str
    comercio: str | None = None  # CUIT del comercio, para los CLIENTE


USUARIOS = [
    DatosUsuario(f"admin@{DOMINIO}", "Laura Gómez", Rol.ADMIN),
    DatosUsuario(f"operador@{DOMINIO}", "Diego Paz", Rol.OPERADOR),
    # Dos comercios de zonas y listas distintas.
    DatosUsuario(f"cliente.centro@{DOMINIO}", "Aurelio Ferreyra", Rol.CLIENTE, "20-29647813-0"),
    DatosUsuario(f"cliente.norte@{DOMINIO}", "Natalia Ríos", Rol.CLIENTE, "30-71584260-9"),
]

# Semanas hacia atrás con pedidos de cada comercio (la 0 es el próximo reparto).
SEMANAS_PASADAS = range(6, 0, -1)
SEMANAS_DEL_INACTIVO = range(6, 2, -1)  # Pidió hasta que se dio de baja.

MOTIVOS_NO_ENTREGADO = {
    (1, 3): "El comercio estaba cerrado al llegar el reparto.",
    (4, 4): "No había nadie para recibir la mercadería; se dejó aviso.",
}
MOTIVO_CANCELADO_EN_PREPARACION = (
    "Faltó mercadería en el depósito; se avisó al comercio y se reprograma."
)
MOTIVO_CANCELADO_POR_CLIENTE = "Cerramos por vacaciones esa semana."
MOTIVO_CANCELADO_PROXIMO = "Hicimos un pedido de más; lo pasamos al reparto siguiente."

# (índice del comercio, semana) con un estado especial; el resto de los pasados queda
# ENTREGADO y los del próximo reparto, CONFIRMADO.
NO_ENTREGADOS = set(MOTIVOS_NO_ENTREGADO)
CANCELADOS_EN_PREPARACION = {(2, 2)}
CANCELADOS_POR_CLIENTE = {(5, 5)}
DESPACHADOS = {(2, 1), (7, 1)}
MODIFICADOS = {(0, 4), (3, 2), (6, 5), (0, 0), (8, 0)}
EN_PREPARACION_PROXIMO = {1, 3}
CANCELADO_PROXIMO = 5


# --- resultado -----------------------------------------------------------------------


@dataclass
class Resumen:
    """Qué se creó en una corrida (lo que ya existía no cuenta)."""

    creados: dict[str, int] = field(default_factory=dict)
    pedidos_existentes: bool = False
    fecha_proximo_reparto: date | None = None

    def sumar(self, que: str, cuantos: int = 1) -> None:
        self.creados[que] = self.creados.get(que, 0) + cuantos


class DemoError(Exception):
    """No se pudo sembrar o borrar la demo; el mensaje explica por qué."""


# --- sembrar -------------------------------------------------------------------------


@transaction.atomic
def sembrar(*, password: str, ahora: datetime | None = None) -> Resumen:
    """Crea lo que falte de la demo. Si algo falla, no queda nada a medias.

    `ahora` es el momento de referencia para los pedidos (por defecto, el actual): los
    del próximo reparto son para la primera fecha de reparto desde ese día, la misma
    que muestra el panel sin filtros.
    """
    ahora = ahora or timezone.now()
    resumen = Resumen()
    zonas = _zonas(resumen)
    listas = _listas(resumen)
    productos = _catalogo(listas, resumen)
    comercios = _comercios(zonas, listas, resumen)
    usuarios = _usuarios(comercios, password, resumen)

    resumen.fecha_proximo_reparto = _proximo_reparto(ahora)
    if Pedido.objects.filter(cliente__in=comercios).exists():
        resumen.pedidos_existentes = True
    else:
        _Pedidos(comercios, productos, usuarios, ahora, resumen).crear()

    # La baja va al final: el comercio inactivo tiene pedidos viejos.
    for datos, comercio in zip(COMERCIOS, comercios, strict=True):
        if not datos.activo and comercio.activo:
            desactivar_cliente(cliente=comercio)
    return resumen


def _zonas(resumen: Resumen) -> dict[str, Zona]:
    zonas = {}
    for nombre, dias, corte, minimo in ZONAS:
        zona = Zona.objects.filter(nombre__iexact=nombre).first()
        if zona is None:
            zona = crear_zona(
                nombre=nombre, dias_reparto=dias, hora_corte=corte, monto_minimo=minimo
            )
            resumen.sumar("zonas")
        zonas[nombre] = zona
    return zonas


def _listas(resumen: Resumen) -> dict[str, ListaPrecios]:
    listas = {}
    for nombre in LISTAS:
        lista = ListaPrecios.objects.filter(nombre__iexact=nombre).first()
        if lista is None:
            lista = crear_lista_precios(nombre=nombre)
            resumen.sumar("listas de precios")
        listas[nombre] = lista
    return listas


def _catalogo(listas: dict[str, ListaPrecios], resumen: Resumen) -> list[Producto]:
    productos = []
    precios: dict[str, list[tuple[int, Decimal]]] = {MINORISTA: [], MAYORISTA: []}
    for nombre_categoria, filas in CATALOGO.items():
        categoria = Categoria.objects.filter(nombre__iexact=nombre_categoria).first()
        if categoria is None:
            categoria = crear_categoria(nombre=nombre_categoria)
            resumen.sumar("categorías")
        for codigo, nombre, presentacion, stock, minorista, mayorista in filas:
            producto = Producto.objects.filter(codigo__iexact=codigo).first()
            if producto is None:
                producto = crear_producto(
                    codigo=codigo,
                    nombre=nombre,
                    presentacion=presentacion,
                    categoria=categoria,
                    stock_disponible=stock,
                )
                resumen.sumar("productos")
            productos.append(producto)
            for lista, precio in ((MINORISTA, minorista), (MAYORISTA, mayorista)):
                if precio is not None:
                    precios[lista].append((producto.pk, Decimal(precio)))

    # Solo los precios que faltan: no pisa los que se hayan cambiado a mano.
    for nombre_lista, pares in precios.items():
        lista = listas[nombre_lista]
        cargados = set(
            Precio.objects.filter(lista=lista, producto__in=productos).values_list(
                "producto_id", flat=True
            )
        )
        nuevos = [(pid, precio) for pid, precio in pares if pid not in cargados]
        if nuevos:
            guardar_precios(lista=lista, precios=nuevos)
            resumen.sumar("precios", len(nuevos))
    return productos


def _comercios(
    zonas: dict[str, Zona], listas: dict[str, ListaPrecios], resumen: Resumen
) -> list[Cliente]:
    comercios = []
    for datos in COMERCIOS:
        comercio = Cliente.objects.filter(cuit=datos.cuit).first()
        if comercio is None:
            comercio = crear_cliente(
                razon_social=datos.razon_social,
                nombre_fantasia=datos.nombre_fantasia,
                cuit=datos.cuit,
                direccion=datos.direccion,
                localidad=datos.localidad,
                telefono=datos.telefono,
                zona=zonas[datos.zona],
                lista_precios=listas[datos.lista],
            )
            resumen.sumar("comercios")
        comercios.append(comercio)
    return comercios


def _usuarios(comercios: list[Cliente], password: str, resumen: Resumen) -> dict[str, Usuario]:
    """Crea los usuarios que falten. A los que ya existen les pone la contraseña de esta
    corrida: DEMO_PASSWORD es la única fuente de la contraseña de la demo."""
    por_cuit = {c.cuit: c for c in comercios}
    usuarios = {}
    for datos in USUARIOS:
        usuario = Usuario.objects.filter(email__iexact=datos.email).first()
        if usuario is None:
            usuario = crear_usuario(
                email=datos.email,
                nombre=datos.nombre,
                rol=datos.rol,
                password=password,
                cliente=por_cuit[datos.comercio] if datos.comercio else None,
            )
            resumen.sumar("usuarios")
        elif not usuario.check_password(password):
            usuario.set_password(password)
            usuario.save(update_fields=["password", "actualizado_en"])
        usuarios[datos.rol if datos.rol != Rol.CLIENTE else datos.comercio] = usuario
    return usuarios


def _proximo_reparto(ahora: datetime) -> date:
    """La fecha que muestra el panel sin filtros: el primer día de reparto desde hoy."""
    dias = {dia for _, dias, _, _ in ZONAS for dia in dias}
    return proximo_reparto(dias, hoy_en_cordoba(ahora))


def _a_las(dia: date, hora: int, minuto: int = 0) -> datetime:
    return datetime.combine(dia, time(hora, minuto), ZONA_HORARIA)


class _Pedidos:
    """Arma los pedidos de la demo, del más viejo al más nuevo (así los números van en el
    orden de las fechas)."""

    def __init__(self, comercios, productos, usuarios, ahora: datetime, resumen: Resumen):
        self.comercios = comercios
        self.productos = productos
        self.ahora = ahora
        self.resumen = resumen
        self.admin = usuarios[Rol.ADMIN]
        self.operador = usuarios[Rol.OPERADOR]
        self.de_comercio = {u.cliente_id: u for k, u in usuarios.items() if k not in Rol.values}
        self.precios = {
            lista.pk: dict(lista.precios.values_list("producto_id", "precio"))
            for lista in {c.lista_precios for c in comercios}
        }

    def crear(self) -> None:
        hoy = hoy_en_cordoba(self.ahora)
        for semana in SEMANAS_PASADAS:
            for i, comercio in enumerate(self.comercios):
                # El comercio dado de baja pidió solo las primeras semanas (y si ya está
                # inactivo, no puede pedir: RN-09).
                if comercio.activo and (COMERCIOS[i].activo or semana in SEMANAS_DEL_INACTIVO):
                    # Cada comercio pide un rato distinto de la mañana.
                    momento = _a_las(hoy - timedelta(weeks=semana), 9, 5 * i)
                    self._pasado(i, comercio, semana, momento)
        proximo = _proximo_reparto(self.ahora)
        for i, comercio in enumerate(self.comercios):
            if COMERCIOS[i].activo and comercio.activo:
                self._proximo(i, comercio, proximo)

    # --- pedidos de repartos pasados ---

    def _pasado(self, i: int, comercio: Cliente, semana: int, momento: datetime) -> None:
        clave = (i, semana)
        pedido = self._crear(i, comercio, semana, momento)
        fecha = pedido.fecha_entrega
        corte = corte_de(fecha, pedido.zona)
        if clave in MODIFICADOS:
            self._modificar(pedido, comercio, momento + timedelta(minutes=40))
        if clave in CANCELADOS_POR_CLIENTE:
            self._cancelar(pedido, self._autor(comercio), momento + timedelta(hours=2),
                           MOTIVO_CANCELADO_POR_CLIENTE)  # fmt: skip
            return
        self._estado(pedido, EstadoPedido.EN_PREPARACION, corte + timedelta(minutes=30))
        if clave in CANCELADOS_EN_PREPARACION:
            self._cancelar(pedido, self.admin, _a_las(fecha, 7), MOTIVO_CANCELADO_EN_PREPARACION)
            return
        self._estado(pedido, EstadoPedido.DESPACHADO, _a_las(fecha, 7, 30))
        if clave in DESPACHADOS:
            return  # Quedó en la calle: el operador todavía no cerró ese reparto.
        if clave in NO_ENTREGADOS:
            self._estado(pedido, EstadoPedido.NO_ENTREGADO, _a_las(fecha, 13, 10),
                         MOTIVOS_NO_ENTREGADO[clave])  # fmt: skip
        else:
            self._estado(pedido, EstadoPedido.ENTREGADO, _a_las(fecha, 10, 5 * i))

    # --- pedidos del próximo reparto (los que ven el panel y el consolidado) ---

    def _proximo(self, i: int, comercio: Cliente, proximo: date) -> None:
        zona = comercio.zona
        if proximo.weekday() in zona.dias_reparto:
            # Para la fecha del panel: antes de su corte (o ahora, si todavía no pasó).
            corte = corte_de(proximo, zona)
            base = min(self.ahora, corte - timedelta(hours=3))
        else:
            # La zona no reparte ese día: pide para su propio próximo reparto.
            corte = None
            base = self.ahora
        momento = base - timedelta(minutes=40 + 3 * i)
        pedido = self._crear(i, comercio, 0, momento)
        if corte is not None and pedido.fecha_entrega != proximo:
            raise DemoError(
                f"El pedido de {comercio} quedó para el {pedido.fecha_entrega} y no para el "
                f"{proximo}."
            )
        if (i, 0) in MODIFICADOS:
            self._modificar(pedido, comercio, momento + timedelta(minutes=20))
        if i in EN_PREPARACION_PROXIMO:
            self._estado(pedido, EstadoPedido.EN_PREPARACION, self.ahora)
        elif i == CANCELADO_PROXIMO:
            # Antes del corte cancela el comercio; después, solo el administrador (RN-11).
            antes = self.ahora < corte_de(pedido.fecha_entrega, pedido.zona)
            autor = self._autor(comercio) if antes else self.admin
            self._cancelar(pedido, autor, self.ahora, MOTIVO_CANCELADO_PROXIMO)

    # --- pasos (siempre con los servicios) ---

    def _autor(self, comercio: Cliente) -> Usuario:
        """El usuario del comercio, si tiene; si no, el operador que toma el pedido por
        teléfono."""
        return self.de_comercio.get(comercio.pk, self.operador)

    def _crear(self, i: int, comercio: Cliente, semana: int, momento: datetime) -> Pedido:
        items = self._items(comercio, desde=i * 7 + semana * 3, variacion=i + semana)
        observaciones = "Entregar por la puerta lateral." if (i + semana) % 5 == 0 else ""
        pedido = crear_pedido(
            cliente=comercio,
            items=items,
            creado_por=self._autor(comercio),
            momento=momento,
            observaciones=observaciones,
        )
        self.resumen.sumar("pedidos")
        return pedido

    def _items(self, comercio: Cliente, *, desde: int, variacion: int, excluir=()) -> list[dict]:
        """Renglones con precio en la lista del comercio y stock suficiente, hasta pasar
        holgado el mínimo de la zona (al menos tres productos)."""
        precios = self.precios[comercio.lista_precios_id]
        stock = dict(
            Producto.objects.filter(pk__in=[p.pk for p in self.productos]).values_list(
                "pk", "stock_disponible"
            )
        )
        objetivo = comercio.zona.monto_minimo * Decimal("1.15")
        items, total = [], Decimal(0)
        for paso in range(len(self.productos)):
            producto = self.productos[(desde + paso) % len(self.productos)]
            cantidad = 2 + (variacion + paso) % 4
            if producto.pk in excluir or producto.pk not in precios:
                continue
            if stock[producto.pk] < cantidad:
                continue
            items.append({"producto": producto.pk, "cantidad": cantidad})
            total += precios[producto.pk] * cantidad
            if total >= objetivo and len(items) >= 3:
                return items
        raise DemoError(f"No hay stock suficiente para armar un pedido de {comercio}.")

    def _modificar(self, pedido: Pedido, comercio: Cliente, momento: datetime) -> None:
        """Le suma bultos al primer producto y agrega otro (el total sube: sigue sobre el
        mínimo)."""
        actuales = [
            {"producto": item.producto_id, "cantidad": item.cantidad}
            for item in pedido.items.order_by("id")
        ]
        actuales[0]["cantidad"] += 2
        extra = self._items(
            comercio, desde=pedido.pk, variacion=0, excluir={a["producto"] for a in actuales}
        )[0]
        modificar_pedido(pedido, [*actuales, extra], self._autor(comercio), momento=momento)
        self.resumen.sumar("modificaciones")

    def _estado(self, pedido: Pedido, estado: str, momento: datetime, motivo: str = "") -> None:
        cambiar_estado(pedido, estado, self.operador, motivo, momento=min(momento, self.ahora))

    def _cancelar(self, pedido: Pedido, usuario: Usuario, momento: datetime, motivo: str) -> None:
        cancelar_pedido(pedido, usuario, momento=min(momento, self.ahora), motivo=motivo)
        self.resumen.sumar("cancelaciones")


# --- borrar --------------------------------------------------------------------------


def _filtro_nombres(campo: str, nombres) -> Q:
    return Q(**{f"{campo}__in": [n.lower() for n in nombres]})


@transaction.atomic
def borrar() -> dict[str, int]:
    """Borra solo los datos de la demo (los identificados en este archivo), con sus
    pedidos. Es la única excepción a la baja lógica (RN-09): son datos de ejemplo.

    Si algo que no es de la demo los usa (por ejemplo, un comercio real en una zona demo o
    un pedido real con un producto demo), no borra nada y lo explica.
    """
    cuits = [c.cuit for c in COMERCIOS]
    codigos = [codigo.lower() for filas in CATALOGO.values() for codigo, *_ in filas]
    borrados = {}

    def contar(nombre, queryset):
        # Solo las filas del modelo (no las que se borran en cascada).
        _, por_modelo = queryset.delete()
        borrados[nombre] = por_modelo.get(queryset.model._meta.label, 0)

    try:
        contar("pedidos", Pedido.objects.filter(cliente__cuit__in=cuits))
        contar(
            "usuarios",
            Usuario.objects.annotate(e=Lower("email")).filter(
                _filtro_nombres("e", [u.email for u in USUARIOS])
            ),
        )
        contar("comercios", Cliente.objects.filter(cuit__in=cuits))
        productos = Producto.objects.annotate(c=Lower("codigo")).filter(c__in=codigos)
        contar("precios", Precio.objects.filter(producto__in=productos))
        contar("productos", productos)
        contar(
            "categorías",
            Categoria.objects.annotate(n=Lower("nombre")).filter(_filtro_nombres("n", CATALOGO)),
        )
        contar(
            "listas de precios",
            ListaPrecios.objects.annotate(n=Lower("nombre")).filter(_filtro_nombres("n", LISTAS)),
        )
        contar(
            "zonas",
            Zona.objects.annotate(n=Lower("nombre")).filter(
                _filtro_nombres("n", [z[0] for z in ZONAS])
            ),
        )
    except ProtectedError as error:
        usados = sorted({str(objeto) for objeto in error.protected_objects})
        raise DemoError(
            "No se borró nada: hay datos que no son de la demo que usan datos de la demo. "
            f"Por ejemplo: {', '.join(usados[:5])}."
        ) from error
    return borrados
