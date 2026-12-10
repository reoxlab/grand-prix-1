"""Render cenital realista de una pista de F1 (Grand Prix 1, Reox Lab).

Codigo nuevo y propio (MIT). Solo reutiliza la GEOMETRIA del registro
``neuro_engine.registro_pistas`` (polilinea central + semiancho, escala
real 1:1) a traves de :mod:`registro`. No usa nada del Autodromo.

Las pistas son DATOS: este modulo nunca modifica ``Pista.centro``,
``Pista.semiancho`` ni ``Pista.longitud_total``; solo los lee y dibuja.

Como funciona (resumen)
-----------------------
1. :func:`preparar_geometria` remuestrea la polilinea cada ``paso`` metros
   y calcula tangente, normal, curvatura y radio suavizados. Con eso
   detecta las curvas (radio < :data:`R_UMBRAL_PIANO`), decide donde van los
   pianos (bordes exterior e interior) y las zonas de escape.
2. :func:`renderizar` evalua, para cada pixel, el punto mas cercano de la
   linea central (``cKDTree``) y de ahi obtiene la distancia lateral ``e`` a
   la pista, la longitud de arco ``s`` y el lado. Todas las capas (pasto,
   siega, sombra, escapes, pianos, asfalto, lineas, goma, meta) son
   funciones de ``(e, s, x, y)``; el ruido es de valor con hash, anclado a
   coordenadas del mundo (no a pixeles), asi que al mover la camara la
   textura no "nada" y el mismo codigo sirve para el simulador Pygame.
3. :func:`dibujar_rotulos` y :func:`dibujar_leyenda` superponen texto con
   PIL sin tapar la pista.

Ancho exagerado (solo visual)
-----------------------------
En vistas de circuito completo a 1920x1080 una pista de 10 m mide 5-8 px.
Por eso :class:`Opciones` admite ``exageracion`` (k >= 1): todo lo que esta
pegado al asfalto (ancho, lineas, pianos, escapes, sombra) se dibuja k veces
mas ancho. La geometria (trazo, longitudes, radios) NO cambia, y la leyenda
del fotograma lo declara. Con ``exageracion=1`` el dibujo es a escala real.

Reutilizacion en Pygame: :func:`renderizar` devuelve un arreglo
``uint8 (alto, ancho, 3)``; con ``pygame.surfarray.make_surface(arr.swapaxes(0, 1))``
se obtiene la superficie de fondo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

import registro

# --------------------------------------------------------------------------
# Constantes de diseno (todas en metros reales salvo que se diga otra cosa)
# --------------------------------------------------------------------------

R_UMBRAL_PIANO: float = 450.0
"""Radio (m) por debajo del cual un tramo cuenta como curva con pianos."""

R_UMBRAL_INTERIOR: float = 220.0
"""Radio (m) por debajo del cual tambien se pone piano en el borde interior."""

LARGO_MIN_CURVA_M: float = 20.0
"""Longitud minima (m) de un tramo curvo para recibir pianos."""

GIRO_MIN_CURVA_DEG: float = 6.0
"""Giro minimo (grados) de un tramo curvo para recibir pianos."""

ANCHO_PIANO_EXT_M: float = 1.0
"""Ancho (m) del piano exterior (aprox. 1 m segun el encargo)."""

ANCHO_PIANO_INT_M: float = 1.2
"""Ancho (m) del piano interior (el de la cuerda, algo mas ancho)."""

LARGO_BLOQUE_PIANO_M: float = 1.2
"""Largo (m) de cada bloque rojo o blanco, medido a lo largo de la pista."""

ANCHO_ESCAPE_M: float = 15.0
"""Ancho maximo (m) de las zonas de escape (grava o asfalto claro)."""

ENTRADA_ESCAPE_M: float = 25.0
"""Metros de escape ANTES de entrar a la curva."""

SALIDA_ESCAPE_M: float = 85.0
"""Metros de escape DESPUES de la curva (el auto se abre en la salida)."""

R_ESCAPE_ASFALTO_M: float = 230.0
"""Curvas con radio minimo mayor a esto (rapidas) llevan escape de asfalto
claro; las mas cerradas llevan grava."""

PASO_M: float = 1.0
"""Paso (m) del remuestreo de la linea central."""

SOL_AZIMUT = np.array([-0.62, 0.78])
"""Direccion HACIA la luz en coordenadas del mundo (noroeste). Las sombras
caen en sentido contrario."""

TIPO_ESCAPE_NINGUNO = 0
TIPO_ESCAPE_GRAVA = 1
TIPO_ESCAPE_ASFALTO = 2

PISTAS_URBANAS: frozenset[str] = frozenset(
    {"monaco", "azerbaiyan", "singapur", "las-vegas", "arabia", "madrid"}
)
"""Claves de circuitos urbanos/callejeros que se renderizan con entorno de
ciudad (calles, edificios, muros) en lugar de pasto y gravilla.

Madrid (Madring 2026) es circuito urbano en vias publicas de la ciudad.
"""

# --------------------------------------------------------------------------
# Estructuras de datos
# --------------------------------------------------------------------------


@dataclass
class Curva:
    """Tramo curvo detectado en la linea central.

    Attributes:
        i_ini: Indice (muestra) donde empieza; puede ser > n si cruza s=0.
        i_fin: Indice exclusivo donde termina.
        signo: +1 si gira a la izquierda, -1 a la derecha.
        radio_min: Radio minimo (m) dentro del tramo.
        giro_deg: Giro total (grados) del tramo.
    """

    i_ini: int
    i_fin: int
    signo: int
    radio_min: float
    giro_deg: float


@dataclass
class GeometriaPista:
    """Geometria remuestreada y derivados de una pista (solo lectura).

    Los arreglos por muestra tienen longitud ``n`` (una muestra cada
    ``paso`` metros). ``lado`` es +1 a la izquierda de la marcha (normal
    ``(nx, ny)``) y -1 a la derecha.
    """

    clave: str
    nombre: str
    pais: str
    semiancho: float
    longitud: float
    paso: float
    s: np.ndarray
    x: np.ndarray
    y: np.ndarray
    tx: np.ndarray
    ty: np.ndarray
    nx: np.ndarray
    ny: np.ndarray
    kappa: np.ndarray
    radio: np.ndarray
    curvas: list[Curva]
    piano_ext: np.ndarray
    piano_int: np.ndarray
    lado_ext: np.ndarray
    escape_ancho: np.ndarray
    escape_tipo: np.ndarray
    escape_lado: np.ndarray
    escape_izq_ancho: np.ndarray
    escape_izq_tipo: np.ndarray
    escape_der_ancho: np.ndarray
    escape_der_tipo: np.ndarray
    linea_off: np.ndarray
    hitos: tuple[tuple[str, float], ...]
    arbol: cKDTree = field(repr=False, default=None)  # type: ignore[assignment]

    @property
    def n(self) -> int:
        """Numero de muestras de la linea central remuestreada."""
        return int(self.s.shape[0])


@dataclass
class Vista:
    """Camara cenital: que parte del mundo se ve y a que escala.

    Attributes:
        ancho: Ancho del fotograma en px.
        alto: Alto del fotograma en px.
        cx: X del mundo (m) en el centro del fotograma.
        cy: Y del mundo (m) en el centro del fotograma.
        escala: Pixeles por metro.
        angulo: Giro de la vista (rad, antihorario) respecto al mundo.
    """

    ancho: int
    alto: int
    cx: float
    cy: float
    escala: float
    angulo: float = 0.0

    def mundo_a_px(self, x: Any, y: Any) -> tuple[Any, Any]:
        """Convierte coordenadas del mundo (m) a pixeles ``(u, v)``.

        Args:
            x: X del mundo (escalar o arreglo).
            y: Y del mundo (escalar o arreglo).

        Returns:
            ``(u, v)`` con v creciendo hacia abajo (la Y del mundo apunta arriba).
        """
        c, s = math.cos(self.angulo), math.sin(self.angulo)
        dx, dy = np.asarray(x) - self.cx, np.asarray(y) - self.cy
        vx = dx * c + dy * s
        vy = -dx * s + dy * c
        return self.ancho / 2 + vx * self.escala, self.alto / 2 - vy * self.escala

    def px_a_mundo(self, u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Convierte pixeles ``(u, v)`` a coordenadas del mundo (m).

        Args:
            u: Columna(s) de pixel (se usa el centro del pixel).
            v: Fila(s) de pixel.

        Returns:
            ``(x, y)`` en metros del mundo.
        """
        vx = (u - self.ancho / 2) / self.escala
        vy = (self.alto / 2 - v) / self.escala
        c, s = math.cos(self.angulo), math.sin(self.angulo)
        return self.cx + vx * c - vy * s, self.cy + vx * s + vy * c


@dataclass
class Opciones:
    """Parametros visuales del render (no tocan la geometria).

    Attributes:
        exageracion: Factor k >= 1 que ensancha solo lo visual pegado a la
            pista (ver docstring del modulo). 1.0 = escala real.
        arboles: Dibuja zonas de arboleda en el pasto lejano.
        sombras: Sombra difusa de la pista sobre el pasto.
        vineta: Oscurece suavemente los bordes del fotograma.
        grano: Grano fino por pixel (deterministico con ``semilla``).
        meta: Dibuja la linea de meta a cuadros en s=0.
        semilla: Semilla de ruido y grano.
        punto_prueba_s: Si no es None, s (m) donde dibujar un auto de
            referencia (5,5 x 2 m) para ver la escala.
        urbano: Fuerza el modo urbano (``True``) o de circuito permanente
            (``False``). Con ``None`` (por defecto) se detecta segun la
            clave de la pista en :data:`PISTAS_URBANAS`.
    """

    exageracion: float = 1.0
    arboles: bool = True
    sombras: bool = True
    vineta: bool = True
    grano: bool = True
    meta: bool = True
    semilla: int = 7
    punto_prueba_s: float | None = None
    urbano: bool | None = None


def es_pista_urbana(clave: str, opc: Opciones | None = None) -> bool:
    """Indica si una pista debe renderizarse en modo urbano.

    Args:
        clave: Clave de la pista en el registro (``"monaco"``, ``"italia"``...).
        opc: Opciones visuales opcionales; si ``opc.urbano`` no es ``None``,
            prevalece sobre la deteccion automatica por clave.

    Returns:
        ``True`` para circuito urbano (calles, edificios, muros) y ``False``
        para circuito permanente (pasto y gravilla).
    """
    if opc is not None and opc.urbano is not None:
        return bool(opc.urbano)
    return clave in PISTAS_URBANAS


# --------------------------------------------------------------------------
# Ruido de valor anclado al mundo
# --------------------------------------------------------------------------


def _hash_red(ix: np.ndarray, iy: np.ndarray, semilla: int) -> np.ndarray:
    """Hash entero 2D -> flotante en [0, 1) para el ruido de valor.

    Args:
        ix: Coordenadas enteras X de la red (int64).
        iy: Coordenadas enteras Y de la red (int64).
        semilla: Semilla entera; distintas semillas dan ruidos independientes.

    Returns:
        Arreglo float32 con valores pseudoaleatorios deterministas en [0, 1).
    """
    h = (
        ix.astype(np.uint32) * np.uint32(374761393)
        + iy.astype(np.uint32) * np.uint32(668265263)
        + np.uint32((semilla * 2246822519 + 3266489917) & 0xFFFFFFFF)
    )
    h ^= h >> np.uint32(13)
    h *= np.uint32(1274126177)
    h ^= h >> np.uint32(16)
    return h.astype(np.float32) * np.float32(1.0 / 4294967296.0)


def ruido_red(u: np.ndarray, v: np.ndarray, semilla: int) -> np.ndarray:
    """Ruido de valor suave sobre una red de lado 1 (interpolacion cubica).

    Args:
        u: Coordenada 1 en unidades de red (float).
        v: Coordenada 2 en unidades de red (float).
        semilla: Semilla del ruido.

    Returns:
        float32 en [0, 1], misma forma que ``u``.
    """
    iu = np.floor(u)
    iv = np.floor(v)
    fu = (u - iu).astype(np.float32)
    fv = (v - iv).astype(np.float32)
    fu = fu * fu * (3.0 - 2.0 * fu)
    fv = fv * fv * (3.0 - 2.0 * fv)
    iu = iu.astype(np.int64)
    iv = iv.astype(np.int64)
    a = _hash_red(iu, iv, semilla)
    b = _hash_red(iu + 1, iv, semilla)
    c = _hash_red(iu, iv + 1, semilla)
    d = _hash_red(iu + 1, iv + 1, semilla)
    return (a + (b - a) * fu) + ((c + (d - c) * fu) - (a + (b - a) * fu)) * fv


def fbm(
    x: np.ndarray,
    y: np.ndarray,
    long_onda: float,
    octavas: int,
    semilla: int,
    m_por_px: float,
) -> np.ndarray:
    """Ruido fractal (suma de octavas) centrado en 0, con filtrado por escala.

    Las octavas cuya longitud de onda es menor que ~2 pixeles se atenuan
    hasta desaparecer (como un mipmap): asi el detalle fino solo aparece
    cuando la camara esta lo bastante cerca y no hay aliasing en vistas
    lejanas.

    Args:
        x: X en las unidades del ruido (normalmente metros del mundo).
        y: Y en las mismas unidades.
        long_onda: Longitud de onda de la primera octava (mismas unidades).
        octavas: Numero de octavas; cada una duplica la frecuencia y
            reduce a la mitad la amplitud.
        semilla: Semilla base (cada octava usa ``semilla + i``).
        m_por_px: Tamano de un pixel en esas unidades, para el filtrado.

    Returns:
        float32 aproximadamente en [-0.5, 0.5]; 0 es el valor medio.
    """
    total = np.zeros(x.shape, dtype=np.float32)
    amp = 1.0
    lw = long_onda
    for i in range(octavas):
        peso = float(np.clip((lw / max(m_por_px, 1e-9) - 1.0) / 1.5, 0.0, 1.0))
        if peso > 0.0:
            total += np.float32(amp * peso) * (ruido_red(x / lw, y / lw, semilla + i) - 0.5)
        amp *= 0.5
        lw *= 0.5
    return total


def copas_arboles(
    x: np.ndarray,
    y: np.ndarray,
    celda: float,
    semilla: int,
    m_por_px: float = 0.2,
) -> np.ndarray:
    """Forma organica de copas de arboles (ruido celular perturbado).

    Cada celda de lado ``celda`` aloja una copa de tamano variable (desde
    brotes pequenos hasta copas grandes); la distancia al centro se deforma
    con ruido de valor para evitar circulos perfectos y el borde se difumina
    suavemente hacia la sombra del follaje.

    Args:
        x: X del mundo (m), arreglo 1D.
        y: Y del mundo (m), arreglo 1D.
        celda: Lado (m) de la celda base.
        semilla: Semilla del patron.
        m_por_px: Tamano del pixel en metros, para suavizar el borde segun zoom.

    Returns:
        float32 en [0, 1] con la iluminacion y cobertura de copa en cada punto.
    """
    u = x / celda
    v = y / celda
    iu = np.floor(u).astype(np.int64)
    iv = np.floor(v).astype(np.int64)
    # Perturbacion organica del contorno para romper la forma circular exacta.
    lobulo = (
        ruido_red(u * 2.6, v * 2.6, semilla + 41) - 0.5
        + 0.45 * (ruido_red(u * 5.4, v * 5.4, semilla + 43) - 0.5)
    )
    borde_suave = max(0.14, 1.5 * m_por_px / celda)
    mejor = np.zeros(x.shape, dtype=np.float32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            cu = iu + di
            cv = iv + dj
            ox = _hash_red(cu, cv, semilla) * 0.72 + 0.14
            oy = _hash_red(cu, cv, semilla + 17) * 0.72 + 0.14
            # Tamano variado entre copas pequenas y grandes.
            rad = _hash_red(cu, cv, semilla + 31) * 0.34 + 0.18
            ddx = u - (cu + ox)
            ddy = v - (cv + oy)
            dist = np.sqrt(ddx * ddx + ddy * ddy)
            dist_org = dist + 0.13 * lobulo * np.minimum(dist / np.maximum(rad, 0.12) + 0.25, 1.2)
            # Luz desde el noroeste y borde difuminado en lugar de corte duro.
            luz = 0.92 - 0.48 * np.clip(dist / rad, 0.0, 1.0) + 0.18 * (-ddx * 0.62 + ddy * 0.78) / rad
            borde_copa = _rampa((rad - dist_org) / borde_suave)
            val = np.clip(luz, 0.0, 1.0) * borde_copa
            mejor = np.maximum(mejor, val.astype(np.float32))
    return mejor


def onda_cuadrada(fase: np.ndarray, px_por_unidad: float) -> np.ndarray:
    """Onda cuadrada suavizada (0/1) de periodo 2, con borde de ~1 px.

    Sirve para los bloques rojo/blanco de los pianos, las bandas de siega y
    los cuadros de meta sin dientes de sierra.

    Args:
        fase: Coordenada en unidades de pista; cada unidad es un bloque.
        px_por_unidad: Pixeles que mide una unidad (para el suavizado).

    Returns:
        float32 en [0, 1]: 1 en bloques "impares", 0 en "pares".
    """
    p = np.mod(fase, 2.0)
    tri = np.abs(p - 1.0)
    return np.clip((tri - 0.5) * px_por_unidad + 0.5, 0.0, 1.0).astype(np.float32)


# --------------------------------------------------------------------------
# Geometria derivada
# --------------------------------------------------------------------------


def _tramos(mascara: np.ndarray) -> list[tuple[int, int]]:
    """Encuentra los tramos consecutivos True de una mascara periodica.

    Args:
        mascara: Arreglo booleano (la ultima muestra enlaza con la primera).

    Returns:
        Lista de ``(i_ini, i_fin)`` con ``i_fin`` exclusivo. Un tramo que
        cruza el indice 0 devuelve ``i_fin > n`` (usar modulo ``n``).
    """
    n = len(mascara)
    if not mascara.any():
        return []
    if mascara.all():
        return [(0, n)]
    desplaza = int(np.argmin(mascara))
    m = np.roll(mascara, -desplaza)
    d = np.diff(np.concatenate([[0], m.astype(np.int8), [0]]))
    ini = np.flatnonzero(d == 1)
    fin = np.flatnonzero(d == -1)
    return [(int(a) + desplaza, int(b) + desplaza) for a, b in zip(ini, fin)]


def _rampa(t: np.ndarray) -> np.ndarray:
    """Interpolacion suave (smoothstep) de 0 a 1 para t en [0, 1].

    Args:
        t: Parametro (se recorta a [0, 1]).

    Returns:
        ``3t^2 - 2t^3`` evaluado en el parametro recortado.
    """
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def preparar_geometria(pista: Any, paso: float = PASO_M) -> GeometriaPista:
    """Remuestrea la pista y calcula curvatura, pianos y escapes.

    NO modifica la ``Pista``: solo lee ``centro``, ``acumulado``,
    ``longitud_total`` y ``semiancho``.

    Args:
        pista: ``Pista`` de neuro-engine (con ``clave_pista`` y
            ``curvas_<clave>`` si se construyo con el registro).
        paso: Separacion (m) entre muestras remuestreadas.

    Returns:
        :class:`GeometriaPista` con tangentes/normales suaves, curvas
        detectadas, mascaras de pianos y perfil de escapes por muestra.
    """
    longitud = float(pista.longitud_total)
    n = int(math.ceil(longitud / paso))
    s = np.arange(n, dtype=np.float64) * (longitud / n)
    paso_real = longitud / n
    pts = np.vstack([pista.centro, pista.centro[:1]])
    x = np.interp(s, pista.acumulado, pts[:, 0])
    y = np.interp(s, pista.acumulado, pts[:, 1])

    # Rumbo por segmento -> tangente suavizada (vector, evita problemas de
    # envolvimiento angular) -> curvatura con signo.
    dx = np.roll(x, -1) - x
    dy = np.roll(y, -1) - y
    rumbo = np.arctan2(dy, dx)
    sig_t = 6.0 / paso_real
    tx = gaussian_filter1d(np.cos(rumbo), sig_t, mode="wrap")
    ty = gaussian_filter1d(np.sin(rumbo), sig_t, mode="wrap")
    norma = np.hypot(tx, ty)
    tx, ty = tx / norma, ty / norma
    nx, ny = -ty, tx  # normal hacia la izquierda de la marcha

    # Curvatura: giro del rumbo suavizado entre muestras vecinas.
    rumbo_s = np.arctan2(ty, tx)
    dth = np.angle(np.exp(1j * (np.roll(rumbo_s, -1) - rumbo_s)))
    kappa = gaussian_filter1d(dth / paso_real, 10.0 / paso_real, mode="wrap")
    radio = 1.0 / np.maximum(np.abs(kappa), 1e-9)

    # Curvas: tramos con radio < umbral, descartando los muy cortos o de poco giro.
    curvas: list[Curva] = []
    for i0, i1 in _tramos(radio < R_UMBRAL_PIANO):
        idx = np.arange(i0, i1) % n
        largo = (i1 - i0) * paso_real
        giro = float(np.degrees(np.sum(np.abs(kappa[idx])) * paso_real))
        if largo < LARGO_MIN_CURVA_M or giro < GIRO_MIN_CURVA_DEG:
            continue
        signo = 1 if float(np.sum(kappa[idx])) > 0 else -1
        curvas.append(Curva(i0, i1, signo, float(radio[idx].min()), giro))

    piano_ext = np.zeros(n, dtype=bool)
    piano_int = np.zeros(n, dtype=bool)
    lado_ext = np.zeros(n, dtype=np.int8)
    esc_ancho = np.zeros(n, dtype=np.float32)
    esc_tipo = np.zeros(n, dtype=np.uint8)
    esc_lado = np.zeros(n, dtype=np.int8)
    esc_izq_ancho = np.zeros(n, dtype=np.float32)
    esc_izq_tipo = np.zeros(n, dtype=np.uint8)
    esc_izq_max = np.zeros(n, dtype=np.float32)
    esc_der_ancho = np.zeros(n, dtype=np.float32)
    esc_der_tipo = np.zeros(n, dtype=np.uint8)
    esc_der_max = np.zeros(n, dtype=np.float32)
    for c in curvas:
        idx = np.arange(c.i_ini, c.i_fin) % n
        piano_ext[idx] = True
        lado_ext[idx] = -c.signo  # el exterior es el lado contrario al giro
        # Piano interior solo en la parte realmente cerrada del tramo.
        cerrada = radio[idx] < R_UMBRAL_INTERIOR
        piano_int[idx[cerrada]] = True

        # Escape en el exterior: desde antes de la curva hasta bien despues.
        a = c.i_ini - int(ENTRADA_ESCAPE_M / paso_real)
        b = c.i_fin + int(SALIDA_ESCAPE_M / paso_real)
        ii = np.arange(a, b)
        t_in = (ii - a) * paso_real / 35.0
        t_out = (b - ii) * paso_real / 55.0
        perfil = (ANCHO_ESCAPE_M * _rampa(t_in) * _rampa(t_out)).astype(np.float32)
        tipo = TIPO_ESCAPE_ASFALTO if c.radio_min > R_ESCAPE_ASFALTO_M else TIPO_ESCAPE_GRAVA
        im = ii % n
        mejor = perfil > esc_ancho[im]
        esc_ancho[im[mejor]] = perfil[mejor]
        esc_tipo[im[mejor]] = tipo
        esc_lado[im[mejor]] = -c.signo

        # Perfiles independientes por lado: evitan cortes en guillotina entre curvas
        # opuestas y suavizan la union entre escapes consecutivos del mismo lado.
        if -c.signo == 1:
            lado_ancho, lado_tipo, lado_max = esc_izq_ancho, esc_izq_tipo, esc_izq_max
        else:
            lado_ancho, lado_tipo, lado_max = esc_der_ancho, esc_der_tipo, esc_der_max
        domina = perfil > lado_max[im]
        lado_max[im[domina]] = perfil[domina]
        lado_tipo[im[domina]] = tipo
        lado_ancho[im] = (
            lado_ancho[im] + perfil - (lado_ancho[im] * perfil) / ANCHO_ESCAPE_M
        ).astype(np.float32)

    # Trazada: la linea de goma se desplaza hacia el interior de la curva.
    kappa_lenta = gaussian_filter1d(kappa, 40.0 / paso_real, mode="wrap")
    linea_off = np.clip(2.0 * np.tanh(kappa_lenta * 120.0), -2.2, 2.2)

    clave = getattr(pista, "clave_pista", "pista")
    hitos: tuple[tuple[str, float], ...] = ()
    try:
        hitos = registro.curvas_de(pista)
    except (AttributeError, KeyError):
        hitos = ()

    geom = GeometriaPista(
        clave=clave,
        nombre=str(getattr(pista, "nombre_pista", clave)),
        pais=str(getattr(pista, "pais_pista", "")),
        semiancho=float(pista.semiancho),
        longitud=longitud,
        paso=paso_real,
        s=s,
        x=x,
        y=y,
        tx=tx,
        ty=ty,
        nx=nx,
        ny=ny,
        kappa=kappa,
        radio=radio,
        curvas=curvas,
        piano_ext=piano_ext,
        piano_int=piano_int,
        lado_ext=lado_ext,
        escape_ancho=esc_ancho,
        escape_tipo=esc_tipo,
        escape_lado=esc_lado,
        escape_izq_ancho=esc_izq_ancho,
        escape_izq_tipo=esc_izq_tipo,
        escape_der_ancho=esc_der_ancho,
        escape_der_tipo=esc_der_tipo,
        linea_off=linea_off.astype(np.float32),
        hitos=hitos,
    )
    geom.arbol = cKDTree(np.column_stack([x, y]))
    return geom


def vista_ajustada(
    geom: GeometriaPista,
    ancho: int = 1920,
    alto: int = 1080,
    margen: tuple[int, int, int, int] = (110, 70, 60, 60),
    rotar: bool = True,
) -> Vista:
    """Calcula la vista que encuadra el circuito completo.

    Args:
        geom: Geometria preparada.
        ancho: Ancho del fotograma (px).
        alto: Alto del fotograma (px).
        margen: ``(arriba, abajo, izquierda, derecha)`` en px (arriba deja
            sitio a la leyenda).
        rotar: Si es True prueba tambien girar la vista 90 grados y elige la
            orientacion con mayor escala, siempre que gane mas de un 12 %
            (solo cambia el encuadre; el trazo no cambia).

    Returns:
        :class:`Vista` centrada en el circuito.
    """
    sup, inf, izq, der = margen
    util_w = ancho - izq - der
    util_h = alto - sup - inf
    mejor: Vista | None = None
    for ang in ((0.0, math.pi / 2) if rotar else (0.0,)):
        c, s = math.cos(ang), math.sin(ang)
        # Coordenadas del circuito en el sistema de la vista (mundo girado -ang).
        vx = geom.x * c + geom.y * s
        vy = -geom.x * s + geom.y * c
        bw = float(vx.max() - vx.min())
        bh = float(vy.max() - vy.min())
        esc = min(util_w / bw, util_h / bh)
        if mejor is not None and esc < mejor.escala * 1.12:
            continue  # girar solo si la ganancia de escala es clara
        # Centro de la vista que deja el circuito centrado en el area util.
        vcx = float((vx.max() + vx.min()) / 2) - ((izq - der) / 2) / esc
        vcy = float((vy.max() + vy.min()) / 2) + ((sup - inf) / 2) / esc
        mejor = Vista(ancho, alto, vcx * c - vcy * s, vcx * s + vcy * c, esc, ang)
    assert mejor is not None
    return mejor


def vista_detalle(
    geom: GeometriaPista,
    s: float,
    escala: float = 5.0,
    ancho: int = 1920,
    alto: int = 1080,
) -> Vista:
    """Vista de detalle centrada en un punto de la pista (escala real).

    Args:
        geom: Geometria preparada.
        s: Longitud de arco (m) del punto a centrar.
        escala: Pixeles por metro (5 px/m = 384 m de ancho de escena).
        ancho: Ancho del fotograma (px).
        alto: Alto del fotograma (px).

    Returns:
        :class:`Vista` sin giro centrada en ``s``.
    """
    j = int(round(s / geom.paso)) % geom.n
    return Vista(ancho, alto, float(geom.x[j]), float(geom.y[j]), escala, 0.0)


def exageracion_auto(geom: GeometriaPista, escala: float, ancho_objetivo_px: float = 14.0,
                     k_max: float = 3.5) -> float:
    """Elige el factor de ensanche visual para que la pista no sea un hilo.

    Args:
        geom: Geometria preparada.
        escala: Pixeles por metro de la vista.
        ancho_objetivo_px: Ancho de pista deseado en pantalla (px).
        k_max: Tope del factor (mas alla se deforman las curvas cerradas).

    Returns:
        ``k`` en ``[1, k_max]``; 1.0 si la pista ya se ve gruesa.
    """
    k = ancho_objetivo_px / (2.0 * geom.semiancho * escala)
    return float(min(max(k, 1.0), k_max))


# --------------------------------------------------------------------------
# Render por pixel
# --------------------------------------------------------------------------


def _mezcla(base: np.ndarray, color: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Mezcla ``color`` sobre ``base`` con cobertura ``alfa`` (in situ).

    Args:
        base: Arreglo (N, 3) float32 que se modifica y devuelve.
        color: Color (N, 3) o (3,) a superponer.
        alfa: Cobertura (N,) en [0, 1].

    Returns:
        ``base`` ya mezclado.
    """
    a = alfa[:, None]
    base += (color - base) * a
    return base


def _textura_asfalto(
    xa: np.ndarray,
    ya: np.ndarray,
    sa: np.ndarray,
    qa: np.ndarray,
    k: float,
    m_px: float,
    sem: int,
    base: np.ndarray,
    rng: np.random.Generator | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Genera textura multi-escala de asfalto (parches, vetas y grano fino).

    Compartida por el asfalto de pista y por los escapes pavimentados para que
    ninguna zona de asfalto se vea como gris plano, tanto en vistas generales
    como en acercamientos de detalle.

    Args:
        xa: Coordenadas X del mundo (m).
        ya: Coordenadas Y del mundo (m).
        sa: Longitud de arco (m).
        qa: Coordenada lateral con signo (unidades de pista).
        k: Factor de exageracion visual.
        m_px: Metros del mundo por pixel.
        sem: Semilla base del ruido.
        base: Color RGB base ``float32 (3,)``.
        rng: Generador opcional para grano fino por pixel.

    Returns:
        Tupla ``(asf, fino)`` donde ``asf`` es ``float32 (N, 3)`` y ``fino``
        es el ruido de alta frecuencia (reutilizable en lineas blancas).
    """
    asf = np.empty((len(xa), 3), dtype=np.float32)
    asf[:] = base
    suave = fbm(xa, ya, 24.0, 3, sem + 595, m_px)
    parche = ruido_red(sa / 55.0, qa / 4.5, sem + 600) - 0.5
    vetas = ruido_red(sa / (9.0 * k), qa / 0.7, sem + 610) - 0.5
    fino = fbm(xa, ya, 0.9, 5, sem + 620, m_px)
    asf *= (1.0 + 0.16 * suave + 0.16 * parche + 0.16 * vetas + 0.38 * fino)[:, None]
    if rng is not None:
        asf *= (1.0 + 0.05 * rng.standard_normal(len(xa)).astype(np.float32))[:, None]
    return asf, fino


def _fondo_urbano(
    X: np.ndarray,
    Y: np.ndarray,
    geom: GeometriaPista,
    k: float,
    m_px: float,
    opc: Opciones,
    rng: np.random.Generator,
) -> np.ndarray:
    """Genera el fondo gris urbano (calles, aceras, plazas y edificios).

    Construye una traza de manzanas y edificios en coordenadas del mundo
    (sin pasto ni gravilla). Los edificios se suprimen de forma integra si
    su huella invadiria la pista o su corredor de seguridad, evitando cortes
    artificiales. Si ``opc.sombras`` esta activo, proyecta sombras solares.

    Args:
        X: Coordenadas X del mundo (m), arreglo 1D de longitud N.
        Y: Coordenadas Y del mundo (m), arreglo 1D de longitud N.
        geom: Geometria preparada de la pista (con ``arbol`` KD).
        k: Factor de exageracion visual de la pista.
        m_px: Metros del mundo por pixel.
        opc: Opciones visuales (usa ``semilla``, ``sombras``, ``grano``).
        rng: Generador aleatorio determinista para el grano fino.

    Returns:
        Arreglo ``float32 (N, 3)`` con el entorno urbano en tonos grises.
    """
    N = len(X)
    sem = opc.semilla
    ang = 0.28
    ca, sa = math.cos(ang), math.sin(ang)
    uc = X * ca + Y * sa
    vc = -X * sa + Y * ca

    L_blq = 58.0
    bi0 = int(math.floor(float(uc.min()) / L_blq)) - 1
    bi1 = int(math.floor(float(uc.max()) / L_blq)) + 1
    ni = bi1 - bi0 + 1

    # Cada columna de manzanas desplaza sus transversales para crear cruces en T.
    col_uc = np.floor(uc / L_blq).astype(np.int64)
    vc_ef = vc + 26.0 * _hash_red(col_uc, np.zeros_like(col_uc), sem + 703)
    bj0_ef = int(math.floor(float(vc_ef.min()) / L_blq)) - 1
    bj1_ef = int(math.floor(float(vc_ef.max()) / L_blq)) + 1
    nj_ef = bj1_ef - bj0_ef + 1
    Bi, Bj = np.meshgrid(np.arange(bi0, bi1 + 1), np.arange(bj0_ef, bj1_ef + 1))
    wu_col = np.where((Bi % 3) == 0, 10.0, 6.2) + 1.4 * _hash_red(Bi, Bi * 0, sem + 701)
    wv_fil = np.where((Bj % 3) == 0, 9.0, 5.8) + 1.4 * _hash_red(Bi, Bj, sem + 702)
    desfase_col = 26.0 * _hash_red(Bi, Bi * 0, sem + 703)
    u_ini = Bi * L_blq + 0.5 * wu_col
    u_fin = (Bi + 1) * L_blq - 0.5 * wu_col
    v_ini = Bj * L_blq - desfase_col + 0.5 * wv_fil
    v_fin = (Bj + 1) * L_blq - desfase_col - 0.5 * wv_fil

    acera = 1.6
    iu0 = u_ini + acera
    iu1 = u_fin - acera
    iv0 = v_ini + acera
    iv1 = v_fin - acera

    # Subdividimos cada manzana en 2 solares con orientacion y tamano variados.
    split_u = _hash_red(Bi, Bj, sem + 705) > 0.5
    frac = 0.36 + 0.28 * _hash_red(Bi, Bj, sem + 706)
    callejon = 2.4

    # Textura base de pavimento / calle urbana (gris oscuro neutro).
    pav_macro = fbm(X, Y, 140.0, 3, sem + 750, m_px)
    pav_fino = fbm(X, Y, 3.5, 5, sem + 755, m_px)
    col = np.empty((N, 3), dtype=np.float32)
    col[:] = np.array([66.0, 68.0, 72.0], dtype=np.float32)
    col *= (1.0 + 0.16 * pav_macro + 0.22 * pav_fino)[:, None]

    ii = np.clip(col_uc - bi0, 0, ni - 1)
    jj = np.clip(np.floor(vc_ef / L_blq).astype(np.int64) - bj0_ef, 0, nj_ef - 1)

    # Precalculamos los 2 edificios por manzana y verificamos que ninguna esquina toque la pista.
    edif_datos: list[tuple[np.ndarray, ...]] = []
    edif_mascaras: list[tuple[np.ndarray, np.ndarray]] = []
    bloque_activo = np.zeros(Bi.shape, dtype=bool)
    h_piso = np.zeros(N, dtype=np.float32)
    margen_pista = k * (geom.semiancho + 6.0)
    for sub in (0, 1):
        if sub == 0:
            su0 = iu0
            su1 = np.where(split_u, iu0 + (iu1 - iu0) * frac - 0.5 * callejon, iu1)
            sv0 = iv0
            sv1 = np.where(split_u, iv1, iv0 + (iv1 - iv0) * frac - 0.5 * callejon)
        else:
            su0 = np.where(split_u, iu0 + (iu1 - iu0) * frac + 0.5 * callejon, iu0)
            su1 = iu1
            sv0 = np.where(split_u, iv0, iv0 + (iv1 - iv0) * frac + 0.5 * callejon)
            sv1 = iv1

        ret_u0 = 0.4 + 1.6 * _hash_red(Bi, Bj, sem + 710 + sub * 10)
        ret_u1 = 0.4 + 1.6 * _hash_red(Bi, Bj, sem + 711 + sub * 10)
        ret_v0 = 0.4 + 1.6 * _hash_red(Bi, Bj, sem + 712 + sub * 10)
        ret_v1 = 0.4 + 1.6 * _hash_red(Bi, Bj, sem + 713 + sub * 10)
        bu0 = su0 + ret_u0
        bu1 = su1 - ret_u1
        bv0 = sv0 + ret_v0
        bv1 = sv1 - ret_v1

        valido = (bu1 - bu0 > 7.5) & (bv1 - bv0 > 7.5) & (
            _hash_red(Bi, Bj, sem + 715 + sub * 10) > 0.08
        )
        # Comprobamos centro y 4 esquinas para acercar edificios sin invadir el circuito.
        cx_uv = 0.5 * (bu0 + bu1)
        cy_uv = 0.5 * (bv0 + bv1)
        for pu, pv in ((cx_uv, cy_uv), (bu0, bv0), (bu1, bv0), (bu0, bv1), (bu1, bv1)):
            px_w = pu * ca - pv * sa
            py_w = pu * sa + pv * ca
            d_pt, _ = geom.arbol.query(np.column_stack([px_w.ravel(), py_w.ravel()]))
            valido &= d_pt.reshape(Bi.shape) > margen_pista

        bloque_activo |= valido
        h_edif = np.where(
            valido, 10.0 + 22.0 * _hash_red(Bi, Bj, sem + 720 + sub * 10), 0.0
        ).astype(np.float32)
        tono = _hash_red(Bi, Bj, sem + 730 + sub * 10)
        edif_datos.append((bu0, bu1, bv0, bv1, valido, h_edif, tono))

        d_b = np.minimum(
            np.minimum(uc - bu0[jj, ii], bu1[jj, ii] - uc),
            np.minimum(vc - bv0[jj, ii], bv1[jj, ii] - vc),
        )
        en_b = np.where(
            valido[jj, ii], np.clip(d_b / max(m_px, 0.25) + 0.5, 0.0, 1.0), 0.0
        ).astype(np.float32)
        edif_mascaras.append((d_b, en_b))
        h_piso = np.maximum(h_piso, np.where(d_b > 0, h_edif[jj, ii], 0.0))

    # Aceras y plazas interiores solo en manzanas con edificios (sin recuadros vacios bajo la pista).
    d_isla = np.minimum(
        np.minimum(uc - u_ini[jj, ii], u_fin[jj, ii] - uc),
        np.minimum(vc - v_ini[jj, ii], v_fin[jj, ii] - vc),
    )
    en_isla = np.where(
        bloque_activo[jj, ii], np.clip(d_isla / max(m_px, 0.25) + 0.5, 0.0, 1.0), 0.0
    ).astype(np.float32)
    en_patio = np.where(
        bloque_activo[jj, ii], np.clip((d_isla - acera) / max(m_px, 0.25) + 0.5, 0.0, 1.0), 0.0
    ).astype(np.float32)
    col_acera = np.array([102.0, 104.0, 104.0], dtype=np.float32) * (
        1.0 + 0.12 * pav_macro + 0.18 * pav_fino
    )[:, None]
    col_patio = np.array([82.0, 84.0, 87.0], dtype=np.float32) * (
        1.0 + 0.14 * pav_macro + 0.20 * pav_fino
    )[:, None]
    _mezcla(col, col_acera, en_isla)
    _mezcla(col, col_patio, en_patio)

    # Sombras proyectadas de edificios (antes de pintar los tejados superiores).
    if opc.sombras:
        sol_u = float(SOL_AZIMUT[0] * ca + SOL_AZIMUT[1] * sa)
        sol_v = float(-SOL_AZIMUT[0] * sa + SOL_AZIMUT[1] * ca)
        sombra_acc = np.zeros(N, dtype=np.float32)
        for dist_s in (5.5, 11.5, 18.0):
            us = uc + dist_s * sol_u
            vs = vc + dist_s * sol_v
            iis = np.clip(np.floor(us / L_blq).astype(np.int64) - bi0, 0, ni - 1)
            vs_ef = vs + 26.0 * _hash_red(
                np.floor(us / L_blq).astype(np.int64),
                np.zeros_like(us, dtype=np.int64),
                sem + 703,
            )
            jjs = np.clip(np.floor(vs_ef / L_blq).astype(np.int64) - bj0_ef, 0, nj_ef - 1)
            h_vec = np.zeros(N, dtype=np.float32)
            for bu0, bu1, bv0, bv1, valido, h_edif, _ in edif_datos:
                en_s = (
                    valido[jjs, iis]
                    & (us >= bu0[jjs, iis])
                    & (us <= bu1[jjs, iis])
                    & (vs >= bv0[jjs, iis])
                    & (vs <= bv1[jjs, iis])
                )
                h_vec = np.maximum(h_vec, np.where(en_s, h_edif[jjs, iis], 0.0))
            sombra_acc += (h_vec > h_piso + dist_s * 1.10).astype(np.float32)
        col *= (1.0 - 0.36 * (sombra_acc / 3.0))[:, None]

    # Pintamos tejados (parapeto, volumen central y textura arquitectonica).
    paleta = np.array(
        [
            [122.0, 125.0, 129.0],  # hormigon gris claro
            [94.0, 98.0, 105.0],    # zinc / pizarra urbana
            [134.0, 134.0, 132.0],  # grava de cubierta
            [128.0, 119.0, 113.0],  # piedra / terracota apagada
        ],
        dtype=np.float32,
    )
    techo_tex = fbm(X, Y, 6.0, 4, sem + 760, m_px)
    for (_, _, _, _, _, h_edif, tono), (d_b, en_b) in zip(edif_datos, edif_mascaras):
        if not np.any(en_b > 0):
            continue
        ib = np.flatnonzero(en_b > 0)
        idx_pal = np.clip((tono[jj[ib], ii[ib]] * len(paleta)).astype(np.int64), 0, len(paleta) - 1)
        col_t = paleta[idx_pal].copy()
        # Ligero brillo por altura y relieve de parapeto en el borde de cubierta.
        alt_f = 0.92 + 0.14 * ((h_edif[jj[ib], ii[ib]] - 10.0) / 22.0)
        db_sub = d_b[ib]
        parapeto = np.where((db_sub > 0.0) & (db_sub < 1.3), 1.08, 1.0).astype(np.float32)
        atico = np.where(db_sub > 5.0, 0.93, 1.0).astype(np.float32)
        col_t *= (alt_f * parapeto * atico * (1.0 + 0.16 * techo_tex[ib]))[:, None]
        sub_c = col[ib]
        _mezcla(sub_c, col_t, en_b[ib])
        col[ib] = sub_c

    if opc.grano:
        col *= (1.0 + 0.05 * rng.standard_normal(N).astype(np.float32))[:, None]
    return col


def _dibujar_muros_urbanos(
    col: np.ndarray,
    e: np.ndarray,
    hw: float,
    wp: np.ndarray,
    w_esc: np.ndarray,
    en_lado_esc: np.ndarray,
    s_real: np.ndarray,
    X: np.ndarray,
    Y: np.ndarray,
    geom: GeometriaPista,
    i: np.ndarray,
    lado: np.ndarray,
    k: float,
    ppu: float,
    m_px: float,
    opc: Opciones,
    rng: np.random.Generator,
) -> float:
    """Dibuja escapes pavimentados compactos y muros/barreras urbanas continuas.

    Sustituye la gravilla de circuito permanente por una zona de seguridad
    pavimentada con textura de asfalto en las curvas mas exigentes y un muro
    de hormigon/guardarrail continuo a ambos lados de la pista, con juntas y
    sombra direccional.

    Args:
        col: Arreglo RGB ``float32 (N, 3)`` modificado in situ.
        e: Distancia lateral al eje en unidades de pista.
        hw: Semiancho de la pista (m).
        wp: Ancho efectivo de piano en cada pixel (0 si no hay piano).
        w_esc: Perfil geometrico de escape (m).
        en_lado_esc: Mascara booleana indicando el lado exterior del escape.
        s_real: Longitud de arco (m) del mundo en cada pixel.
        X: X del mundo (m).
        Y: Y del mundo (m).
        geom: Geometria preparada.
        i: Indice de muestra mas cercana por pixel.
        lado: Signo lateral (+1 izquierda, -1 derecha).
        k: Factor de exageracion visual.
        ppu: Pixeles por unidad de pista.
        m_px: Metros por pixel.
        opc: Opciones visuales.
        rng: Generador de grano.

    Returns:
        Margen extra (en unidades de pista) ocupado por los muros respecto al
        borde del asfalto, util para la mascara de rotulos.
    """
    sem = opc.semilla
    # Escapatoria pavimentada compacta en curvas (sin gravilla) suavizada por lado
    # para que el muro fluya sin escalones ni muescas en cambios de direccion.
    sigma_m = 18.0 / geom.paso
    w_izq_arr = gaussian_filter1d(np.minimum(geom.escape_izq_ancho * 0.22, 3.2), sigma_m, mode="wrap")
    w_der_arr = gaussian_filter1d(np.minimum(geom.escape_der_ancho * 0.22, 3.2), sigma_m, mode="wrap")
    fi = np.mod(s_real / geom.paso, geom.n)
    i0 = np.floor(fi).astype(np.int64) % geom.n
    i1 = (i0 + 1) % geom.n
    t_i = (fi - np.floor(fi)).astype(np.float32)
    w_izq = w_izq_arr[i0] * (1 - t_i) + w_izq_arr[i1] * t_i
    w_der = w_der_arr[i0] * (1 - t_i) + w_der_arr[i1] * t_i
    w_urb = np.where(lado == 1, w_izq, w_der)
    margen_muro = np.maximum(wp, max(ANCHO_PIANO_EXT_M, 2.4 / ppu) + 0.25) + w_urb
    ea = e - hw

    # Asfalto de escapatoria / arcen entre el piano y el muro.
    en_arcen = (e > hw) & (ea < margen_muro + 0.25)
    if en_arcen.any():
        ia = np.flatnonzero(en_arcen)
        cob_a = np.clip((ea[ia] + 0.3) * ppu + 0.5, 0.0, 1.0) * np.clip(
            (margen_muro[ia] - ea[ia]) * ppu + 0.5, 0.0, 1.0
        )
        col_a, _ = _textura_asfalto(
            X[ia],
            Y[ia],
            s_real[ia],
            (e[ia] * lado[ia]).astype(np.float32),
            k,
            m_px,
            sem + 450,
            np.array([64.0, 66.0, 70.0], dtype=np.float32),
            rng if opc.grano else None,
        )
        sub = col[ia]
        _mezcla(sub, col_a, cob_a.astype(np.float32))
        col[ia] = sub

    # Muro de hormigon continuo + barrera metalica a ambos lados de la pista.
    ancho_muro = max(0.85, 2.3 / ppu)
    m0 = margen_muro
    m1 = margen_muro + ancho_muro

    if opc.sombras:
        en_sombra = (e > hw) & (ea >= m1 - 0.1) & (ea < m1 + 3.0)
        if en_sombra.any():
            is_ = np.flatnonzero(en_sombra)
            n_x = geom.nx[i[is_]] * lado[is_]
            n_y = geom.ny[i[is_]] * lado[is_]
            a_favor = -(n_x * SOL_AZIMUT[0] + n_y * SOL_AZIMUT[1])
            factor = 0.25 + 0.75 * np.clip(0.5 + 0.9 * a_favor, 0.0, 1.0)
            somb = factor * np.exp(-(ea[is_] - m1[is_]) / 1.2)
            col[is_] *= (1.0 - 0.45 * somb)[:, None]

    en_muro = (e > hw) & (ea > m0 - 0.4) & (ea < m1 + 0.4)
    if en_muro.any():
        im = np.flatnonzero(en_muro)
        cob_m = np.clip((ea[im] - m0[im]) * ppu + 0.5, 0.0, 1.0) * np.clip(
            (m1[im] - ea[im]) * ppu + 0.5, 0.0, 1.0
        )
        t_m = np.clip((ea[im] - m0[im]) / max(ancho_muro, 1e-3), 0.0, 1.0)
        # Cresta mas clara al centro del muro y juntas de bloques cada 4 m.
        perfil = 0.90 + 0.22 * np.exp(-0.5 * ((t_m - 0.45) / 0.22) ** 2)
        juntas = np.where((s_real[im] % 4.0) < 0.18, 0.78, 1.0).astype(np.float32)
        tex_m = 1.0 + 0.14 * fbm(X[im], Y[im], 1.5, 3, sem + 780, m_px)
        col_m = np.array([186.0, 188.0, 186.0], dtype=np.float32) * (
            perfil * juntas * tex_m
        )[:, None]
        sub = col[im]
        _mezcla(sub, col_m.astype(np.float32), cob_m.astype(np.float32))
        col[im] = sub

    return float(ancho_muro + 0.45)


def _fondo_permanente(
    X: np.ndarray,
    Y: np.ndarray,
    e: np.ndarray,
    hw: float,
    s_u: np.ndarray,
    geom: GeometriaPista,
    i: np.ndarray,
    lado: np.ndarray,
    ppu: float,
    m_px: float,
    vista: Vista,
    opc: Opciones,
    rng: np.random.Generator,
) -> np.ndarray:
    """Genera el fondo de circuito permanente: pasto con siega, arboleda y sombra.

    Args:
        X: Coordenadas X del mundo (m).
        Y: Coordenadas Y del mundo (m).
        e: Distancia al eje en unidades de pista.
        hw: Semiancho de la pista (m).
        s_u: Longitud de arco en unidades de pista.
        geom: Geometria preparada.
        i: Indice de muestra mas cercana por pixel.
        lado: Signo lateral (+1 izquierda, -1 derecha).
        ppu: Pixeles por unidad de pista.
        m_px: Metros por pixel.
        vista: Camara actual.
        opc: Opciones visuales.
        rng: Generador de grano fino.

    Returns:
        Arreglo ``float32 (N, 3)`` con el pasto, arboleda y sombra de pista.
    """
    N = len(X)
    sem = opc.semilla
    borde = np.maximum(e - hw, 0.0)
    ancho_banda = 7.0
    # Franjas continuas a lo largo del trazo (sin saltos de fase que produzcan costuras).
    bandas = onda_cuadrada(borde / ancho_banda, ancho_banda * ppu)
    ang_f = 0.61
    prox = X * math.cos(ang_f) + Y * math.sin(ang_f)
    bandas_lejos = onda_cuadrada(prox / 26.0, 26.0 * vista.escala)
    mezcla_lejos = _rampa((borde - 25.0) / 40.0).astype(np.float32)
    bandas = bandas * (1 - mezcla_lejos) + bandas_lejos * mezcla_lejos

    verde = np.array([54.0, 100.0, 38.0], dtype=np.float32)
    col = np.empty((N, 3), dtype=np.float32)
    col[:] = verde
    zona = fbm(X, Y, 280.0, 3, sem + 100, m_px)
    col[:, 0] *= 1.0 + 0.55 * zona
    col[:, 1] *= 1.0 + 0.25 * zona
    col[:, 2] *= 1.0 - 0.30 * zona
    col *= (0.93 + 0.14 * bandas)[:, None]
    lejania = 1.0 - 0.34 * (1.0 - np.exp(-borde / 75.0))
    col *= lejania[:, None]
    textura = fbm(X, Y, 6.0, 6, sem + 200, m_px)
    col *= (1.0 + 0.34 * textura)[:, None]
    if opc.grano:
        col *= (1.0 + 0.07 * rng.standard_normal(N).astype(np.float32))[:, None]

    if opc.arboles:
        lejos = np.clip((borde - 34.0) / 30.0, 0.0, 1.0)
        dens = fbm(X, Y, 15.0, 3, sem + 300, m_px) + 0.5
        umbral = 0.69 - 0.26 * np.clip((borde - 40.0) / 160.0, 0.0, 1.0)
        copa = _rampa((dens - umbral) / 0.18) * lejos
        ia_t = np.flatnonzero(copa > 0.01)
        if len(ia_t):
            cel = 6.5
            forma = copas_arboles(X[ia_t], Y[ia_t], cel, sem + 310, m_px)
            detalle = fbm(X[ia_t], Y[ia_t], 1.6, 3, sem + 312, m_px) + 0.5
            nitidez = float(np.clip((cel * vista.escala - 2.5) / 3.0, 0.0, 1.0))
            shade = forma * (0.76 + 0.48 * detalle)
            shade = nitidez * shade + (1 - nitidez) * 0.45
            oscuro = np.array([16.0, 38.0, 20.0], dtype=np.float32)
            claro = np.array([62.0, 100.0, 42.0], dtype=np.float32)
            col_arbol = oscuro + (claro - oscuro) * np.clip(shade, 0, 1)[:, None]
            # Borde de copa suavizado: mezcla mas tenue cuando forma es baja.
            peso_copa = copa[ia_t] * (0.45 + 0.55 * np.clip(forma * 1.4, 0.0, 1.0))
            sub = col[ia_t]
            _mezcla(sub, col_arbol.astype(np.float32), peso_copa.astype(np.float32))
            col[ia_t] = sub

    if opc.sombras:
        n_x = geom.nx[i] * lado
        n_y = geom.ny[i] * lado
        a_favor = -(n_x * SOL_AZIMUT[0] + n_y * SOL_AZIMUT[1])
        factor = 0.30 + 0.70 * np.clip(0.5 + 0.9 * a_favor, 0.0, 1.0)
        sombra = factor * np.exp(-borde / 5.5) * (e > hw)
        col *= (1.0 - 0.42 * sombra)[:, None]
    return col


def _campos(geom: GeometriaPista, vista: Vista) -> dict[str, np.ndarray]:
    """Calcula, para cada pixel, su posicion respecto a la linea central.

    Args:
        geom: Geometria preparada (con el arbol KD).
        vista: Camara.

    Returns:
        Diccionario de arreglos planos (N = ancho*alto): ``X``, ``Y`` del
        mundo (float64); ``d`` distancia al eje (m); ``lat`` distancia
        lateral con signo (+ izquierda); ``s`` longitud de arco sin envolver;
        ``i`` indice de la muestra mas cercana.
    """
    v, u = np.mgrid[0 : vista.alto, 0 : vista.ancho]
    X, Y = vista.px_a_mundo(u.ravel() + 0.5, v.ravel() + 0.5)
    d, i = geom.arbol.query(np.column_stack([X, Y]), workers=-1)
    dx = X - geom.x[i]
    dy = Y - geom.y[i]
    lat = dx * geom.nx[i] + dy * geom.ny[i]
    avance = dx * geom.tx[i] + dy * geom.ty[i]
    s = i * geom.paso + avance
    return {"X": X, "Y": Y, "d": d, "lat": lat, "s": s, "i": i}


def renderizar(
    geom: GeometriaPista,
    vista: Vista,
    opc: Opciones | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Dibuja la pista (sin rotulos) como imagen RGB.

    Args:
        geom: Geometria de :func:`preparar_geometria`.
        vista: Camara (encuadre y escala).
        opc: Opciones visuales; por defecto :class:`Opciones` ().

    Returns:
        ``(imagen, info)``: ``imagen`` es ``uint8 (alto, ancho, 3)``;
        ``info`` trae ``escala``, ``exageracion``, ``mascara_pista`` (bool
        alto x ancho, True donde hay asfalto, piano o muro), ``urbano``
        (bool) y las unidades usadas.
    """
    opc = opc or Opciones()
    k = float(max(opc.exageracion, 1.0))
    H, W = vista.alto, vista.ancho
    F = _campos(geom, vista)
    X, Y, i = F["X"], F["Y"], F["i"]
    hw = geom.semiancho
    m_px = 1.0 / vista.escala  # metros del mundo por pixel
    ppu = vista.escala * k  # pixeles por unidad de pista (e)
    e = (F["d"] / k).astype(np.float32)  # distancia al eje en unidades de pista
    lado = np.where(F["lat"] >= 0, 1, -1).astype(np.int8)
    q = e * lado  # lateral con signo, en unidades de pista
    s_u = (F["s"] / k).astype(np.float64)  # arco en unidades de pista
    N = H * W
    rng = np.random.default_rng(opc.semilla)
    sem = opc.semilla

    urbano = es_pista_urbana(geom.clave, opc)
    if urbano:
        col = _fondo_urbano(X, Y, geom, k, m_px, opc, rng)
    else:
        col = _fondo_permanente(X, Y, e, hw, s_u, geom, i, lado, ppu, m_px, vista, opc, rng)

    # Pianos: ancho real, con un minimo en pixeles para que se vean en vistas
    # lejanas (a escala de detalle estos minimos no actuan).
    wp_ext = max(ANCHO_PIANO_EXT_M, 2.4 / ppu)
    wp_int = max(ANCHO_PIANO_INT_M, 2.6 / ppu)
    largo_bloque = max(LARGO_BLOQUE_PIANO_M, 3.0 / ppu)
    ext_on = geom.piano_ext[i] & (lado == geom.lado_ext[i])
    int_on = geom.piano_int[i] & (lado == -geom.lado_ext[i])
    wp = np.where(ext_on, wp_ext, np.where(int_on, wp_int, 0.0))

    # Perfil de escape interpolado en s por cada lado (evita escalones y guillotinas).
    fi = np.mod(F["s"] / geom.paso, geom.n)
    i0 = np.floor(fi).astype(np.int64) % geom.n
    i1 = (i0 + 1) % geom.n
    t_i = (fi - np.floor(fi)).astype(np.float32)
    w_esc_izq = geom.escape_izq_ancho[i0] * (1 - t_i) + geom.escape_izq_ancho[i1] * t_i
    w_esc_der = geom.escape_der_ancho[i0] * (1 - t_i) + geom.escape_der_ancho[i1] * t_i
    w_esc = np.where(lado == 1, w_esc_izq, w_esc_der)
    en_lado_esc = w_esc > 0.0

    # ---------------- Escapes o muros urbanos ----------------
    margen_mascara = 0.3 + max(wp_ext, wp_int)
    if urbano:
        margen_muro = _dibujar_muros_urbanos(
            col, e, hw, wp, w_esc, en_lado_esc, F["s"], X, Y, geom, i, lado, k, ppu, m_px, opc, rng
        )
        margen_mascara = max(margen_mascara, margen_muro)
    else:
        activo = (w_esc > 0.2) & (e > hw)
        if activo.any():
            ia = np.flatnonzero(activo)
            ea = e[ia] - hw
            piano_w = np.where(wp[ia] > 0, wp[ia], 0.0)
            irregular = 1.0 + 0.10 * (ruido_red(F["s"][ia] / 18.0, ea * 0 + 3.0, sem + 400) - 0.5)
            limite = piano_w + w_esc[ia] * irregular
            cob = np.clip((limite - ea) * ppu + 0.5, 0.0, 1.0) * np.clip(
                (ea - piano_w + 0.5) * ppu + 0.5, 0.0, 1.0
            )
            tipo = np.where(
                lado[ia] == 1, geom.escape_izq_tipo[i[ia]], geom.escape_der_tipo[i[ia]]
            )
            xa, ya = X[ia], Y[ia]
            # grava: beige con motas y rastrillado a lo largo de la pista
            grano_g = fbm(xa, ya, 0.9, 4, sem + 410, m_px)
            suave_g = fbm(xa, ya, 25.0, 2, sem + 415, m_px)
            rastr = ruido_red(F["s"][ia] / 25.0, e[ia] / 0.45, sem + 420) - 0.5
            col_g = np.array([156.0, 142.0, 114.0], dtype=np.float32) * (
                1.0 + 0.30 * grano_g + 0.35 * suave_g + 0.14 * rastr
            )[:, None]
            if opc.grano:
                col_g *= (1.0 + 0.10 * rng.standard_normal(len(ia)).astype(np.float32))[:, None]
            # asfalto de escape con la misma textura multi-escala que la pista (nunca gris plano)
            col_a, _ = _textura_asfalto(
                xa,
                ya,
                F["s"][ia],
                (e[ia] * lado[ia]).astype(np.float32),
                k,
                m_px,
                sem + 430,
                np.array([76.0, 78.0, 82.0], dtype=np.float32),
                rng if opc.grano else None,
            )
            col_e = np.where((tipo == TIPO_ESCAPE_GRAVA)[:, None], col_g, col_a).astype(np.float32)
            sub = col[ia]
            _mezcla(sub, col_e, cob.astype(np.float32))
            col[ia] = sub

    # ---------------- Pianos rojo/blanco ----------------
    zona_p = (wp > 0) & (e > hw - 0.3) & (e < hw + wp + 0.3)
    if zona_p.any():
        ip = np.flatnonzero(zona_p)
        ep = e[ip] - hw
        wpp = wp[ip]
        cob = np.clip((ep + 0.0) * ppu + 0.5, 0.0, 1.0) * np.clip((wpp - ep) * ppu + 0.5, 0.0, 1.0)
        blanco = onda_cuadrada(s_u[ip] / largo_bloque, largo_bloque * ppu)
        rojo_c = np.array([188.0, 26.0, 32.0], dtype=np.float32)
        blan_c = np.array([228.0, 228.0, 222.0], dtype=np.float32)
        col_p = rojo_c + (blan_c - rojo_c) * blanco[:, None]
        # Relieve: el borde exterior del piano es algo mas claro y hay suciedad.
        grad = 0.90 + 0.18 * np.clip(ep / np.maximum(wpp, 1e-3), 0, 1)
        ensucia = fbm(X[ip], Y[ip], 0.7, 3, sem + 500, m_px)
        col_p = col_p * (grad * (1.0 + 0.30 * ensucia))[:, None]
        sub = col[ip]
        _mezcla(sub, col_p.astype(np.float32), cob.astype(np.float32))
        col[ip] = sub

    # ---------------- Asfalto ----------------
    cob_pista = np.clip((hw - e) * ppu + 0.5, 0.0, 1.0).astype(np.float32)
    zona_a = cob_pista > 0
    ia = np.flatnonzero(zona_a)
    ea = e[ia]
    qa = q[ia]
    sa = F["s"][ia]
    xa, ya = X[ia], Y[ia]
    asf, fino = _textura_asfalto(
        xa, ya, sa, qa, k, m_px, sem, np.array([54.0, 56.0, 60.0], dtype=np.float32)
    )
    # Goma: dos huellas de rueda y una banda ancha siguiendo la trazada.
    off = geom.linea_off[i[ia]]
    qr = qa - off
    banda_ancha = np.exp(-0.5 * (qr / 1.9) ** 2)
    huellas = np.exp(-0.5 * ((np.abs(qr) - 0.95) / 0.38) ** 2)
    irregular = 0.8 + 0.4 * (ruido_red(sa / 30.0, qa * 0 + 1.0, sem + 630))
    goma = (0.17 * banda_ancha + 0.13 * huellas) * irregular
    asf *= (1.0 - goma)[:, None]
    # Polvo / "marbles" fuera de la trazada y mas claro hacia los bordes.
    polvo = _rampa((np.abs(qr) - 3.0) / 1.5) * (0.05 + 0.08 * (ruido_red(xa / 0.5, ya / 0.5, sem + 640)))
    asf += (polvo * 60.0)[:, None]
    # Lineas blancas continuas en ambos bordes.
    ancho_l = max(0.32, 1.4 / ppu)
    centro_l = hw - 0.12 - ancho_l / 2
    cob_l = np.clip((ancho_l / 2 - np.abs(ea - centro_l)) * ppu + 0.5, 0.0, 1.0)
    linea = np.array([222.0, 222.0, 218.0], dtype=np.float32)
    _mezcla(asf, linea * (0.92 + 0.12 * fino[:, None]), (0.92 * cob_l).astype(np.float32))
    # Linea de meta a cuadros en s=0 (2 filas x ancho completo).
    if opc.meta:
        sw = ((sa / k + 0.5 * geom.longitud / k) % (geom.longitud / k)) - 0.5 * geom.longitud / k
        en_meta = (np.abs(sw) <= 1.0) & (ea <= hw - 0.2)
        if en_meta.any():
            ca = onda_cuadrada(sw[en_meta] + 1.0, ppu)
            cb = onda_cuadrada(qa[en_meta] + hw, ppu)
            xor = ca * (1 - cb) + (1 - ca) * cb
            col_m = 28.0 + (232.0 - 28.0) * xor
            asf[en_meta] = col_m[:, None] * np.ones((1, 3), dtype=np.float32)
    sub = col[ia]
    _mezcla(sub, asf, cob_pista[ia])
    col[ia] = sub

    # ---------------- Auto de referencia (opcional) ----------------
    img = col.reshape(H, W, 3)
    mascara = (e <= hw + margen_mascara).reshape(H, W)

    # ---------------- Vineta y grano final ----------------
    if opc.vineta:
        v, u = np.mgrid[0:H, 0:W]
        rx = (u - W / 2) / (W / 2)
        ry = (v - H / 2) / (H / 2)
        r = np.sqrt(rx * rx + ry * ry * 0.8)
        vig = 1.0 - 0.34 * _rampa((r - 0.55) / 0.85)
        img *= vig[:, :, None].astype(np.float32)
    out = np.clip(img, 0, 255).astype(np.uint8)
    info = {
        "escala": vista.escala,
        "exageracion": k,
        "mascara_pista": mascara,
        "px_por_unidad": ppu,
        "urbano": urbano,
    }
    if opc.punto_prueba_s is not None:
        out = _dibujar_auto(out, geom, vista, k, opc.punto_prueba_s)
    return out, info


def _dibujar_auto(img: np.ndarray, geom: GeometriaPista, vista: Vista, k: float, s: float) -> np.ndarray:
    """Dibuja un rectangulo de 5,5 x 2 m orientado a lo largo de la pista.

    Sirve solo como referencia de escala (punto de prueba opcional).

    Args:
        img: Imagen RGB uint8 ya renderizada.
        geom: Geometria preparada.
        vista: Camara.
        k: Exageracion visual (el auto NO se agranda: es de tamano real).
        s: Longitud de arco (m) donde colocarlo.

    Returns:
        Imagen con el auto dibujado.
    """
    j = int(round(s / geom.paso)) % geom.n
    cx, cy = geom.x[j], geom.y[j]
    tx, ty = geom.tx[j], geom.ty[j]
    nx, ny = geom.nx[j], geom.ny[j]
    media_l, media_a = 2.75, 1.0
    esq = [(+media_l, +media_a), (+media_l, -media_a), (-media_l, -media_a), (-media_l, +media_a)]
    pol = []
    for a, b in esq:
        u, v = vista.mundo_a_px(cx + a * tx + b * nx, cy + a * ty + b * ny)
        pol.append((float(u), float(v)))
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    d.polygon(pol, fill=(236, 190, 40), outline=(20, 20, 20))
    return np.asarray(im)


# --------------------------------------------------------------------------
# Texto: rotulos de curvas y leyenda
# --------------------------------------------------------------------------


def _fuente(tam: int, negrita: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Carga una fuente DejaVu (incluida con Matplotlib) o la de PIL.

    Args:
        tam: Tamano en pixeles.
        negrita: True para DejaVu Sans Bold.

    Returns:
        Objeto de fuente de PIL.
    """
    try:
        import matplotlib

        nombre = "DejaVuSans-Bold.ttf" if negrita else "DejaVuSans.ttf"
        return ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / nombre), tam)
    except Exception:  # noqa: BLE001 - cualquier fallo -> fuente por defecto
        return ImageFont.load_default()


def nombre_corto(nombre: str) -> str:
    """Quita el parentesis final de un hito ("Ascari (derecha)" -> "Ascari").

    Args:
        nombre: Nombre del hito tal cual esta en el registro.

    Returns:
        Nombre sin el sufijo entre parentesis.
    """
    return nombre.split(" (")[0].strip() if " (" in nombre else nombre


def _agrupar_hitos_con_miembros(
    hitos: tuple[tuple[str, float], ...],
    max_salto_m: float = 320.0,
) -> list[tuple[str, float, tuple[float, ...]]]:
    """Fusiona hitos consecutivos cercanos con el mismo nombre corto.

    Solo une hitos cuya separacion respecto al anterior del grupo no supera
    ``max_salto_m``: asi complejos enlazados como Ascari (~200 m entre vertices)
    quedan en un unico rotulo, mientras curvas homonimas separadas por una
    recta larga (First Curve T1/T2 o New Holland T13/T14) mantienen su rotulo
    sobre cada curva.

    Args:
        hitos: Pares ``(nombre, s)`` del registro.
        max_salto_m: Separacion maxima (m) entre hitos consecutivos del grupo.

    Returns:
        Lista ``(nombre_corto, s_medio, miembros_s)``.
    """
    grupos: list[tuple[str, list[float]]] = []
    for nom, s in hitos:
        corto = nombre_corto(nom)
        sf = float(s)
        if grupos and grupos[-1][0] == corto and abs(sf - grupos[-1][1][-1]) <= max_salto_m:
            grupos[-1][1].append(sf)
        else:
            grupos.append((corto, [sf]))
    return [(n, float(np.mean(v)), tuple(v)) for n, v in grupos]


def agrupar_hitos(
    hitos: tuple[tuple[str, float], ...],
    max_salto_m: float = 320.0,
) -> list[tuple[str, float]]:
    """Fusiona hitos consecutivos cercanos con el mismo nombre corto (Ascari x3 -> 1).

    Args:
        hitos: Pares ``(nombre, s)`` del registro.
        max_salto_m: Separacion maxima (m) entre hitos consecutivos para
            fusionarlos en un unico rotulo.

    Returns:
        Lista ``(nombre_corto, s_medio)`` sin repeticiones consecutivas cercanas.
    """
    return [(n, s_med) for n, s_med, _ in _agrupar_hitos_con_miembros(hitos, max_salto_m)]


def _suma_rect(ii: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> int:
    """Suma de una mascara en un rectangulo usando su imagen integral.

    Args:
        ii: Imagen integral (alto+1, ancho+1).
        x0: Columna izquierda (inclusive).
        y0: Fila superior (inclusive).
        x1: Columna derecha (exclusiva).
        y1: Fila inferior (exclusiva).

    Returns:
        Numero de pixeles True dentro del rectangulo.
    """
    return int(ii[y1, x1] - ii[y0, x1] - ii[y1, x0] + ii[y0, x0])


def dibujar_rotulos(
    img: np.ndarray,
    geom: GeometriaPista,
    vista: Vista,
    info: dict[str, Any],
    reservados: list[tuple[int, int, int, int]] | None = None,
    tam_fuente: int = 17,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Escribe los nombres de las curvas donde quepan sin tapar la pista.

    Para cada hito prueba posiciones a ambos lados de la pista (alejandose
    en pasos) y deslizando a lo largo de la tangente; elige la primera cuyo
    rectangulo queda dentro del fotograma, no toca asfalto/pianos ni choca
    con otros rotulos o zonas reservadas. Si no hay sitio, omite el rotulo.

    Args:
        img: Imagen RGB uint8 de :func:`renderizar`.
        geom: Geometria preparada (aporta ``hitos``).
        vista: Camara usada para renderizar.
        info: Diccionario devuelto por :func:`renderizar` (usa
            ``mascara_pista`` y ``exageracion``).
        reservados: Rectangulos ``(x0, y0, x1, y1)`` ya ocupados (leyenda).
        tam_fuente: Tamano del texto en px.

    Returns:
        ``(imagen, rotulos)``; ``rotulos`` lista de dicts con ``texto``,
        ``caja`` (x0, y0, x1, y1) y ``s``.
    """
    mascara = info["mascara_pista"]
    H, W = mascara.shape
    ii = np.zeros((H + 1, W + 1), dtype=np.int32)
    ii[1:, 1:] = np.cumsum(np.cumsum(mascara.astype(np.int32), axis=0), axis=1)
    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im)
    fuente = _fuente(tam_fuente)
    ocupados = list(reservados or [])
    colocados: list[dict[str, Any]] = []
    k = info["exageracion"]
    hw_px = geom.semiancho * k * vista.escala
    margen = 5

    def choca(c: tuple[int, int, int, int]) -> bool:
        """True si la caja c sale del cuadro, toca la pista o pisa otro texto."""
        x0, y0, x1, y1 = c
        if x0 < 8 or y0 < 8 or x1 > W - 8 or y1 > H - 8:
            return True
        if _suma_rect(ii, x0 - margen, y0 - margen, x1 + margen, y1 + margen) > 0:
            return True
        for o in ocupados:
            if not (x1 < o[0] - 3 or x0 > o[2] + 3 or y1 < o[1] - 3 or y0 > o[3] + 3):
                return True
        return False

    def en_cuadro(u: float, v: float) -> bool:
        """True si el punto ancla de la curva esta dentro del fotograma visible."""
        return 4.0 <= u <= W - 4.0 and 4.0 <= v <= H - 4.0

    for nombre, s_medio, miembros in _agrupar_hitos_con_miembros(geom.hitos):
        visibles: list[tuple[float, float, float]] = []
        for sm in miembros:
            jm = int(round(sm / geom.paso)) % geom.n
            um, vm = vista.mundo_a_px(geom.x[jm], geom.y[jm])
            if en_cuadro(float(um), float(vm)):
                visibles.append((sm, float(um), float(vm)))

        j_med = int(round(s_medio / geom.paso)) % geom.n
        u_med, v_med = vista.mundo_a_px(geom.x[j_med], geom.y[j_med])
        med_visible = en_cuadro(float(u_med), float(v_med))

        # Si el complejo completo esta en pantalla se usa su punto medio; en
        # acercamientos de detalle (p. ej. Chicane o Castillo) se ancla al
        # vertice visible mas centrado y se omiten curvas fuera de pantalla.
        if med_visible and len(visibles) == len(miembros):
            s = s_medio
        elif visibles:
            s = min(
                visibles,
                key=lambda item: (item[1] - W / 2.0) ** 2 + (item[2] - H / 2.0) ** 2,
            )[0]
        else:
            continue

        j = int(round(s / geom.paso)) % geom.n
        u0, v0 = vista.mundo_a_px(geom.x[j], geom.y[j])
        un, vn = vista.mundo_a_px(geom.x[j] + geom.nx[j], geom.y[j] + geom.ny[j])
        nvec = np.array([un - u0, vn - v0], dtype=float)
        nvec /= max(np.linalg.norm(nvec), 1e-9)
        tvec = np.array([-nvec[1], nvec[0]])
        caja_t = dr.textbbox((0, 0), nombre, font=fuente, stroke_width=2)
        tw, th = caja_t[2] - caja_t[0], caja_t[3] - caja_t[1]
        # Lado preferido: el exterior de la curva (hay mas sitio y se ve mejor).
        pref = int(geom.lado_ext[j]) if geom.lado_ext[j] != 0 else 1
        elegido = None
        for dist in range(0, 160, 8):
            for lado in (pref, -pref):
                for desliza in (0, 26, -26, 52, -52, 90, -90):
                    dv = lado * nvec
                    a = np.array([u0, v0]) + dv * (hw_px + 14 + dist) + tvec * desliza
                    cx = a[0] + dv[0] * tw / 2
                    cy = a[1] + dv[1] * th / 2
                    caja = (int(cx - tw / 2), int(cy - th / 2), int(cx + tw / 2), int(cy + th / 2))
                    if not choca(caja):
                        elegido = (caja, a, dv)
                        break
                if elegido:
                    break
            if elegido:
                break
        if not elegido:
            continue
        caja, a, dv = elegido
        borde = np.array([u0, v0]) + dv * (hw_px + 3)
        dr.line([tuple(borde), tuple(a)], fill=(240, 240, 235), width=1)
        dr.text(
            (caja[0] - caja_t[0], caja[1] - caja_t[1]),
            nombre,
            font=fuente,
            fill=(250, 250, 245),
            stroke_width=2,
            stroke_fill=(12, 16, 12),
        )
        ocupados.append(caja)
        colocados.append({"texto": nombre, "caja": caja, "s": s})
    return np.asarray(im), colocados


def dibujar_leyenda(
    img: np.ndarray,
    geom: GeometriaPista,
    vista: Vista,
    info: dict[str, Any],
    titulo: bool = True,
) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    """Dibuja titulo, escala grafica y la nota de ancho exagerado.

    Args:
        img: Imagen RGB uint8.
        geom: Geometria (nombre, pais, longitud, curvas).
        vista: Camara (para la barra de escala).
        info: Diccionario de :func:`renderizar` (exageracion).
        titulo: Si es False solo se dibuja la barra de escala.

    Returns:
        ``(imagen, cajas)`` con los rectangulos ocupados por la leyenda
        (para que los rotulos no los pisen).
    """
    im = Image.fromarray(img)
    dr = ImageDraw.Draw(im)
    H, W = img.shape[:2]
    cajas: list[tuple[int, int, int, int]] = []
    f1, f2, f3 = _fuente(36), _fuente(20, False), _fuente(15, False)
    sombra = dict(stroke_width=2, stroke_fill=(8, 12, 8))
    if titulo:
        dr.text((42, 26), geom.nombre, font=f1, fill=(255, 255, 250), **sombra)
        n_curvas = len(agrupar_hitos(geom.hitos)) if geom.hitos else len(geom.curvas)
        sub = f"{geom.pais}  ·  {geom.longitud / 1000:.3f} km".replace(".", ",")
        dr.text((44, 72), sub, font=f2, fill=(235, 235, 225), **sombra)
        del n_curvas
        cajas.append((30, 20, 30 + 760, 108))
    # Barra de escala: largo "redondo" que mida ~150-260 px.
    candidatos = (10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000)
    metros = min(candidatos, key=lambda m: abs(m * vista.escala - 220.0))
    px = metros * vista.escala
    x0, y0 = 44, H - 52
    dr.rectangle([x0, y0, x0 + px, y0 + 5], fill=(245, 245, 240), outline=(10, 10, 10))
    et = f"{metros} m" if metros < 1000 else f"{metros // 1000} km"
    dr.text((x0, y0 - 24), et, font=f2, fill=(250, 250, 245), **sombra)
    k = info["exageracion"]
    nota = "Escala real 1:1 en la longitud del trazo" + (
        f"  ·  ancho de pista dibujado x{k:.1f} (solo visual)" if k > 1.05 else ""
    )
    dr.text((x0, y0 + 12), nota.replace(".", ","), font=f3, fill=(225, 225, 215), stroke_width=1, stroke_fill=(8, 12, 8))
    cajas.append((30, H - 90, int(x0 + max(px, 620)), H - 12))
    return np.asarray(im), cajas


# --------------------------------------------------------------------------
# API de alto nivel
# --------------------------------------------------------------------------


def renderizar_pista(
    clave: str,
    ancho: int = 1920,
    alto: int = 1080,
    vista: Vista | None = None,
    opc: Opciones | None = None,
    rotulos: bool = True,
    titulo: bool = True,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Renderiza un fotograma completo de una pista a partir de su clave.

    Args:
        clave: Clave del registro (``"italia"``, ``"austria"``, ``"monaco"``...).
        ancho: Ancho del fotograma (px), 1920 por defecto.
        alto: Alto del fotograma (px), 1080 por defecto.
        vista: Camara; si es None encuadra el circuito completo.
        opc: Opciones visuales; si ``opc.exageracion`` es 1.0 y no se dio
            ``vista``, se elige el ensanche automatico para circuito completo.
        rotulos: Dibuja los nombres de las curvas.
        titulo: Dibuja la leyenda (titulo y datos).

    Returns:
        ``(imagen, info)``: imagen ``uint8 (alto, ancho, 3)``; ``info`` con
        ``geom``, ``vista``, ``escala``, ``exageracion``, ``rotulos``.
    """
    pista = registro.construir_pista(clave)
    geom = preparar_geometria(pista)
    completa = vista is None
    if vista is None:
        vista = vista_ajustada(geom, ancho, alto)
    opc = opc or Opciones()
    if completa and opc.exageracion == 1.0:
        opc = Opciones(**{**opc.__dict__, "exageracion": exageracion_auto(geom, vista.escala)})
    img, info = renderizar(geom, vista, opc)
    img, cajas = dibujar_leyenda(img, geom, vista, info, titulo=titulo)
    colocados: list[dict[str, Any]] = []
    if rotulos:
        img, colocados = dibujar_rotulos(img, geom, vista, info, reservados=cajas)
    info.update({"geom": geom, "vista": vista, "rotulos": colocados, "pista": pista})
    return img, info


def guardar_png(img: np.ndarray, ruta: str | Path) -> Path:
    """Guarda un arreglo RGB uint8 como PNG (crea el directorio si falta).

    Args:
        img: Imagen ``uint8 (alto, ancho, 3)``.
        ruta: Destino del archivo ``.png``.

    Returns:
        La ruta escrita.
    """
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(ruta, format="PNG", compress_level=4)
    return ruta
