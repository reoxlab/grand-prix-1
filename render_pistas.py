"""Renderiza fotogramas PNG 1920x1080 de las pistas de F1 (Grand Prix 1).

Uso (desde la raiz del proyecto, con el venv)::

    .venv/bin/python render_pistas.py                 # las 24 pistas + detalles clave
    .venv/bin/python render_pistas.py italia monaco   # solo esas
    .venv/bin/python render_pistas.py --solo-clave    # solo las 6 obligatorias

Salida en ``out/frames/``:

- ``<clave>.png``: circuito completo (p. ej. ``italia.png``).
- ``<clave>-detalle.png``: acercamiento a escala real (5 px/m) sobre una
  curva representativa (una por pista, ver ``CURVA_DETALLE``). Sirve para
  revisar pianos, escapes, asfalto y pasto sin el ensanche visual de la vista
  general.

La geometria sale del registro de neuro-engine y no se modifica.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import render_pista as rp
import registro

RAIZ = Path(__file__).resolve().parent
SALIDA_DEFECTO = RAIZ / "out" / "frames"

PISTAS_CLAVE: tuple[str, ...] = (
    "italia",
    "austria",
    "monaco",
    "gran-bretana",
    "belgica",
    "brasil",
)
"""Las 6 pistas de entrega obligatoria."""

CURVA_DETALLE: dict[str, str] = {
    "australia": "Senna",
    "china": "Caracol (T1)",
    "japon": "130R (T15)",
    "barein": "Michael Schumacher (T1)",
    "arabia": "Curva 13 (peraltada)",
    "miami": "Chicane (T14)",
    "monaco": "Loews (horquilla)",
    "canada": "Muro de los Campeones (T13)",
    "espana": "La Caixa (T10)",
    "austria": "Remus",
    "gran-bretana": "Becketts (primera)",
    "belgica": "Eau Rouge",
    "hungria": "Curva 1",
    "paises-bajos": "Tarzan",
    "italia": "Parabolica",
    "madrid": "La Monumental",
    "azerbaiyan": "Castillo (T8)",
    "singapur": "Curva 13 (Anderson Bridge)",
    "estados-unidos": "Curva 1 (subida)",
    "mexico": "Curva 17 (Peraltada)",
    "brasil": "Curva 1 (Senna S)",
    "las-vegas": "Curva 4 (Sphere)",
    "catar": "Curva 1",
    "abu-dabi": "Curva 5 (horquilla)",
}
"""Hito del registro sobre el que se centra el fotograma de detalle.

Una entrada por pista del calendario (24): la curva representativa de cada
circuito, elegida entre los hitos del registro.
"""


def renderizar_una(args: tuple[str, str, bool]) -> tuple[str, float, list[str]]:
    """Renderiza y guarda los PNG de una pista (apta para multiproceso).

    Args:
        args: Tupla ``(clave, carpeta_salida, con_detalle)``.

    Returns:
        ``(clave, segundos, rutas)`` con el tiempo total y los archivos escritos.
    """
    clave, carpeta, con_detalle = args
    t0 = time.time()
    carpeta_p = Path(carpeta)
    rutas: list[str] = []
    img, _ = rp.renderizar_pista(clave, 1920, 1080)
    rutas.append(str(rp.guardar_png(img, carpeta_p / f"{clave}.png")))
    if con_detalle and clave in CURVA_DETALLE:
        pista = registro.construir_pista(clave)
        geom = rp.preparar_geometria(pista)
        objetivo = CURVA_DETALLE[clave]
        s = next(s for n, s in geom.hitos if n == objetivo)
        vista = rp.vista_detalle(geom, s, escala=5.0)
        img_d, _ = rp.renderizar_pista(
            clave, vista=vista, opc=rp.Opciones(punto_prueba_s=s + 35.0), titulo=False
        )
        rutas.append(str(rp.guardar_png(img_d, carpeta_p / f"{clave}-detalle.png")))
    return clave, time.time() - t0, rutas


def principal(argv: list[str] | None = None) -> int:
    """Punto de entrada: renderiza las pistas pedidas en paralelo.

    Args:
        argv: Argumentos de linea de comandos (None usa ``sys.argv``).

    Returns:
        Codigo de salida (0 si todo fue bien).
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pistas", nargs="*", help="claves a renderizar (por defecto las 24)")
    ap.add_argument("--solo-clave", action="store_true", help="solo las 6 pistas obligatorias")
    ap.add_argument("--salida", default=str(SALIDA_DEFECTO), help="carpeta de salida")
    ap.add_argument("--jobs", type=int, default=3, help="procesos en paralelo (cada uno usa ~1,5 GB)")
    ap.add_argument("--sin-detalle", action="store_true", help="no generar los fotogramas de detalle")
    a = ap.parse_args(argv)

    todas = list(registro.cargar_registro().ORDEN_CALENDARIO)
    if a.pistas:
        claves = a.pistas
    elif a.solo_clave:
        claves = list(PISTAS_CLAVE)
    else:
        claves = todas
    desconocidas = [c for c in claves if c not in todas]
    if desconocidas:
        print("claves desconocidas:", desconocidas, file=sys.stderr)
        return 2
    trabajos = [(c, a.salida, not a.sin_detalle) for c in claves]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        for clave, seg, rutas in pool.map(renderizar_una, trabajos):
            print(f"{clave:15s} {seg:5.1f}s  " + ", ".join(Path(r).name for r in rutas), flush=True)
    print(f"listo: {len(claves)} pistas en {time.time() - t0:.0f}s -> {a.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
