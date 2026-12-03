"""Genera los SVG del logo de Preventa: completo (vertical), horizontal, solo ícono y la
versión simplificada para el favicon. Ver docs/marca.md.

El texto se convierte a trazos con Montserrat (licencia OFL), así el logo no depende de
las fuentes instaladas. Se corre a mano, solo si cambia el diseño:

    pip install fonttools
    # Montserrat[wght].ttf de https://github.com/google/fonts/tree/main/ofl/montserrat
    python scripts/generar_logo.py Montserrat[wght].ttf <carpeta de salida>

Después se copian los SVG a src/assets/marca/ y favicon.svg a public/.
"""

import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FUENTE, SALIDA = Path(sys.argv[1]), Path(sys.argv[2])
SALIDA.mkdir(parents=True, exist_ok=True)

# Paleta de la familia (sacada del logo de Contrata).
MARINO = "#12294b"
PETROLEO = "#1a6f87"
DORADO = "#d4b064"
DORADO_OSCURO = "#b08f4f"


# --- Texto a trazos ----------------------------------------------------------------------


def fuente(peso):
    return instantiateVariableFont(TTFont(FUENTE), {"wght": peso}, inplace=False)


def texto(f, cadena, x, y_base, alto_mayus, espaciado=0.0):
    """Path SVG del texto, con la altura de las mayúsculas en `alto_mayus` unidades.
    Devuelve (d, ancho)."""
    cap = f["OS/2"].sCapHeight
    escala = alto_mayus / cap
    glifos = f.getGlyphSet()
    cmap = f.getBestCmap()
    pen = SVGPathPen(glifos, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    cursor = 0.0
    for i, letra in enumerate(cadena):
        nombre = cmap[ord(letra)]
        t = TransformPen(pen, (escala, 0, 0, -escala, x + cursor, y_base))
        glifos[nombre].draw(t)
        cursor += glifos[nombre].width * escala
        if i < len(cadena) - 1:
            cursor += espaciado * alto_mayus
    return pen.getCommands(), cursor


def ancho(f, cadena, alto_mayus, espaciado=0.0):
    return texto(f, cadena, 0, 0, alto_mayus, espaciado)[1]


# --- Ícono -------------------------------------------------------------------------------

CX, CY, R = 32.0, 35.0, 27.0


def medialuna(desde, hasta, grosor, pasos=48):
    """Arco con forma de medialuna: grueso en el medio y en punta en los extremos.
    Ángulos en grados, sentido horario desde +x (como SVG)."""
    afuera, adentro = [], []
    for i in range(pasos + 1):
        t = i / pasos
        a = math.radians(desde + (hasta - desde) * t)
        g = grosor * math.sin(math.pi * t) ** 0.8
        afuera.append((CX + R * math.cos(a), CY + R * math.sin(a)))
        adentro.append((CX + (R - g) * math.cos(a), CY + (R - g) * math.sin(a)))
    puntos = afuera + adentro[::-1]
    return "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in puntos) + "Z"


def icono(prefijo="", simple=False):
    """Elementos del ícono en una caja de 64 × 64. `prefijo` evita ids repetidos si el
    SVG se usa en línea más de una vez. `simple` es para el favicon (16 y 32 px): sin
    cinta, tilde ni filetes blancos, que a ese tamaño son ruido, y con arcos más gruesos."""
    g = f"{prefijo}degrade"
    # Caja (paquete) en perspectiva isométrica: sale por la abertura de arriba del aro,
    # como el documento del logo de Contrata.
    T, L, C, Rr = (32, 5), (13.5, 15.5), (32, 26), (50.5, 15.5)
    alto = 21
    B, LB, RB = (32, 26 + alto), (13.5, 15.5 + alto), (50.5, 15.5 + alto)

    def poli(*ps):
        return "M" + " L".join(f"{x} {y}" for x, y in ps) + "Z"

    # Cinta de embalar dorada sobre la tapa y bajando por el frente izquierdo.
    m1 = ((T[0] + Rr[0]) / 2, (T[1] + Rr[1]) / 2)
    m2 = ((L[0] + C[0]) / 2, (L[1] + C[1]) / 2)
    cinta_ancho = 3.2
    # Tilde dorado en la cara derecha (pedido confirmado).
    tilde = "M37.5 34.2 L41.3 37.6 L47 29.8"
    grosor = 8.5 if simple else 6.2
    caras = f"""
  <path d="{poli(T, Rr, C, L)}" fill="{DORADO}"/>
  <path d="{poli(L, C, B, LB)}" fill="{MARINO}"/>
  <path d="{poli(C, Rr, RB, B)}" fill="{PETROLEO}"/>"""
    detalle = "" if simple else f"""
  <path d="M{m2[0]} {m2[1]} L{m1[0]} {m1[1]}" stroke="{DORADO_OSCURO}" stroke-width="{cinta_ancho}"/>
  <path d="{tilde}" fill="none" stroke="#fff" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="{poli(L, C, B, LB)}" fill="none" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>
  <path d="{poli(C, Rr, RB, B)}" fill="none" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>
  <path d="{poli(T, Rr, C, L)}" fill="none" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/>"""
    return f"""
  <defs>
    <linearGradient id="{g}" x1="0" y1="1" x2="0.4" y2="0">
      <stop offset="0" stop-color="{MARINO}"/>
      <stop offset="1" stop-color="{PETROLEO}"/>
    </linearGradient>
  </defs>
  <path d="{medialuna(97, 230, grosor)}" fill="url(#{g})"/>
  <path d="{medialuna(310, 443, grosor)}" fill="{DORADO}"/>{caras}{detalle}"""


def svg(ancho_vb, alto_vb, cuerpo, titulo):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho_vb:.2f} {alto_vb:.2f}" role="img" aria-labelledby="titulo">
  <title id="titulo">{titulo}</title>{cuerpo}
</svg>
"""


def main():
    negrita = fuente(800)
    media = fuente(500)

    # 1. Solo ícono.
    (SALIDA / "preventa-icono.svg").write_text(svg(64, 64, icono(), "Preventa"))
    (SALIDA / "favicon.svg").write_text(svg(64, 64, icono(simple=True), "Preventa"))

    # 2. Completo, vertical: ícono arriba, PREVENTA y la bajada entre filetes dorados.
    cap = 22
    esp = 0.04
    w_nombre = ancho(negrita, "PREVENTA", cap, esp)
    bajada = "PEDIDOS MAYORISTAS"
    cap_b = 7.6
    esp_b = 0.28
    w_bajada = ancho(media, bajada, cap_b, esp_b)
    ancho_total = max(w_nombre, w_bajada + 8) + 4
    tam_icono = 96
    y_nombre = tam_icono + 12 + cap
    d_nombre, _ = texto(negrita, "PREVENTA", (ancho_total - w_nombre) / 2, y_nombre, cap, esp)
    y_filete1 = y_nombre + 9
    y_bajada = y_filete1 + 6 + cap_b
    d_bajada, _ = texto(media, bajada, (ancho_total - w_bajada) / 2, y_bajada, cap_b, esp_b)
    y_filete2 = y_bajada + 6
    x0, x1 = (ancho_total - w_bajada) / 2 - 2, (ancho_total + w_bajada) / 2 + 2
    escala = tam_icono / 64
    cuerpo = f"""
  <g transform="translate({(ancho_total - tam_icono) / 2:.2f} 0) scale({escala})">{icono("v-")}
  </g>
  <path d="{d_nombre}" fill="{MARINO}"/>
  <path d="M{x0:.2f} {y_filete1:.2f}H{x1:.2f}M{x0:.2f} {y_filete2:.2f}H{x1:.2f}" stroke="{DORADO_OSCURO}" stroke-width="1.2"/>
  <path d="{d_bajada}" fill="{MARINO}"/>"""
    (SALIDA / "preventa-logo.svg").write_text(
        svg(ancho_total, y_filete2 + 2, cuerpo, "Preventa — Pedidos mayoristas")
    )

    # 3. Completo, horizontal (encabezado): ícono a la izquierda y PREVENTA.
    cap_h = 20
    w_h = ancho(negrita, "PREVENTA", cap_h, esp)
    tam = 44
    d_h, _ = texto(negrita, "PREVENTA", tam + 9, tam / 2 + cap_h / 2 + 1.5, cap_h, esp)
    cuerpo = f"""
  <g transform="scale({tam / 64})">{icono("h-")}
  </g>
  <path d="{d_h}" fill="{MARINO}"/>"""
    (SALIDA / "preventa-logo-horizontal.svg").write_text(
        svg(tam + 9 + w_h + 1, tam, cuerpo, "Preventa")
    )


main()
