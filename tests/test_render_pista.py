"""Pruebas del render de pistas: geometria intacta, pianos solo en curvas, smoke.

Todas usan el registro real de neuro-engine (24 pistas F1 1:1).
"""

from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

import registro
import render_pista as rp
import render_pistas as rps

CLAVES_24 = tuple(registro.cargar_registro().ORDEN_CALENDARIO)

# Longitudes (m) medidas en el registro el 9 dic 2026, antes de escribir el
# render: si alguien toca la geometria de las pistas, estos valores avisan.
LONGITUD_REFERENCIA = {
    "italia": 5793.0,
    "austria": 4318.0,
    "monaco": 3336.953,
    "gran-bretana": 5891.0,
    "belgica": 7004.0,
    "brasil": 4309.724,
}


@pytest.fixture(scope="module")
def geoms() -> dict:
    """Geometria preparada de las 24 pistas (se calcula una sola vez)."""
    return {c: rp.preparar_geometria(registro.construir_pista(c)) for c in CLAVES_24}


def _radio_local_crudo(geom: rp.GeometriaPista, pista, j: int, semi: float = 15.0) -> float:
    """Radio local (m) calculado de forma independiente sobre la polilinea cruda.

    Mide el cambio de rumbo de la polilinea original entre ``s - semi`` y
    ``s + semi`` (sin pasar por el suavizado del render).

    Args:
        geom: Geometria (solo para ``longitud``).
        pista: ``Pista`` original (se lee ``centro`` y ``acumulado``).
        j: Indice de muestra remuestreada donde medir.
        semi: Semi-ventana (m).

    Returns:
        Radio aproximado ``2*semi / |delta_rumbo|`` (inf en recta).
    """
    pts = np.vstack([pista.centro, pista.centro[:1]])
    L = geom.longitud

    def rumbo(s: float) -> float:
        s = s % L
        k = int(np.searchsorted(pista.acumulado, s, side="right")) - 1
        k = min(max(k, 0), len(pista.centro) - 1)
        d = pts[k + 1] - pts[k]
        return float(np.arctan2(d[1], d[0]))

    s0 = geom.s[j]
    dth = rumbo(s0 + semi) - rumbo(s0 - semi)
    dth = (dth + np.pi) % (2 * np.pi) - np.pi
    return float("inf") if abs(dth) < 1e-9 else 2 * semi / abs(dth)


def _giro_abs_crudo(geom: rp.GeometriaPista, pista, j: int, semi: float = 60.0) -> float:
    """Giro total absoluto (grados) de la polilinea cruda en ``s +- semi``.

    A diferencia del radio por cambio neto de rumbo, suma ``|d rumbo|`` y por
    tanto detecta tambien eses (izquierda-derecha) que se compensan.

    Args:
        geom: Geometria (longitud y muestras).
        pista: ``Pista`` original.
        j: Indice de muestra remuestreada.
        semi: Semi-ventana (m).

    Returns:
        Suma de giros absolutos en grados dentro de la ventana.
    """
    pts = np.vstack([pista.centro, pista.centro[:1]])
    ss = (geom.s[j] + np.arange(-semi, semi + 1e-9, 2.0)) % geom.longitud
    k = np.clip(np.searchsorted(pista.acumulado, ss, side="right") - 1, 0, len(pista.centro) - 1)
    d = pts[k + 1] - pts[k]
    rumbo = np.arctan2(d[:, 1], d[:, 0])
    dth = np.angle(np.exp(1j * np.diff(rumbo)))
    return float(np.degrees(np.sum(np.abs(dth))))


def test_geometria_no_cambia_con_el_render():
    """El render y la preparacion no alteran longitud, curvas ni semiancho."""
    for clave, ref in LONGITUD_REFERENCIA.items():
        pista = registro.construir_pista(clave)
        antes = (
            pista.centro.copy(),
            pista.acumulado.copy(),
            float(pista.longitud_total),
            float(pista.semiancho),
            tuple(registro.curvas_de(pista)),
        )
        geom = rp.preparar_geometria(pista)
        vista = rp.vista_ajustada(geom, 320, 180, margen=(10, 10, 10, 10))
        rp.renderizar(geom, vista, rp.Opciones(exageracion=2.0, arboles=True))
        rp.renderizar(geom, rp.vista_detalle(geom, 100.0, 5.0, 320, 180), rp.Opciones())
        assert np.array_equal(pista.centro, antes[0]), clave
        assert np.array_equal(pista.acumulado, antes[1]), clave
        assert pista.longitud_total == antes[2], clave
        assert pista.semiancho == antes[3] == 5.0, clave
        assert tuple(registro.curvas_de(pista)) == antes[4], clave
        # Longitud igual a la medida de referencia (tolerancia de redondeo).
        assert abs(antes[2] - ref) < 0.01, (clave, antes[2], ref)
        # El remuestreo conserva la longitud (cuerda vs. arco, < 0,05 %).
        cerrada = np.column_stack([geom.x, geom.y])
        cerrada = np.vstack([cerrada, cerrada[:1]])
        largo = float(np.sum(np.hypot(*np.diff(cerrada, axis=0).T)))
        assert abs(largo - ref) / ref < 5e-4, (clave, largo, ref)


def test_hitos_de_curvas_coinciden_con_el_registro(geoms):
    """Cada pista conserva exactamente las curvas que declara el registro."""
    reg = registro.cargar_registro().REGISTRO_PISTAS
    for clave in CLAVES_24:
        assert len(geoms[clave].hitos) == reg[clave]["curvas"], clave


def test_pianos_solo_en_curvas(geoms):
    """Las muestras con piano estan en curva (radio bajo el umbral), no en recta."""
    total_piano = 0
    for clave in CLAVES_24:
        g = geoms[clave]
        pista = registro.construir_pista(clave)
        idx = np.flatnonzero(g.piano_ext)
        total_piano += len(idx)
        # 1) radio suavizado del render bajo el umbral en toda muestra con piano
        assert np.all(g.radio[idx] < rp.R_UMBRAL_PIANO + 1e-6), clave
        # 2) medida independiente sobre la polilinea cruda (ventana de +-20 m):
        #    la mediana esta bajo el umbral y casi todo (p95) bajo 2x el umbral;
        #    el desfase en los bordes de cada tramo se debe al suavizado.
        paso = max(1, len(idx) // 150)
        crudos = np.array([_radio_local_crudo(g, pista, int(j), semi=20.0) for j in idx[::paso]])
        assert np.median(crudos) < rp.R_UMBRAL_PIANO, (clave, np.median(crudos))
        assert np.percentile(crudos, 95) < 2.0 * rp.R_UMBRAL_PIANO, (clave, np.percentile(crudos, 95))
        # 2b) el punto medio de cada curva detectada es curva tambien en la medida cruda
        for c in g.curvas:
            medio = ((c.i_ini + c.i_fin) // 2) % g.n
            assert _radio_local_crudo(g, pista, medio, semi=20.0) < 1.6 * rp.R_UMBRAL_PIANO, (clave, medio)
        # 3) el piano interior es un subconjunto del exterior y aun mas cerrado
        assert not np.any(g.piano_int & ~g.piano_ext), clave
        assert np.all(g.radio[np.flatnonzero(g.piano_int)] < rp.R_UMBRAL_INTERIOR + 1e-6), clave
        # 4) en rectas (rumbo casi constante en +-60 m) no hay piano
        for j in range(0, g.n, 20):
            if _giro_abs_crudo(g, pista, j, semi=60.0) < 1.0:
                assert not g.piano_ext[j], (clave, j)
    assert total_piano > 0


def test_escapes_van_en_el_exterior_de_la_curva(geoms):
    """En el vertice de cada curva el escape (si lo hay) queda en su lado exterior."""
    for clave in ("italia", "monaco", "belgica", "gran-bretana"):
        g = geoms[clave]
        assert (g.escape_ancho > 0.5).any(), clave
        ok = total = 0
        for c in g.curvas:
            medio = ((c.i_ini + c.i_fin) // 2) % g.n
            if g.escape_ancho[medio] > 0.5:
                total += 1
                ok += int(g.escape_lado[medio] == -c.signo == g.lado_ext[medio])
        assert total > 0 and ok / total >= 0.8, (clave, ok, total)


def test_nombres_de_curvas_de_monza(geoms):
    """Los rotulos de Monza incluyen las curvas pedidas."""
    nombres = [n for n, _ in rp.agrupar_hitos(geoms["italia"].hitos)]
    for esperado in ("Curva Grande", "Lesmo 1", "Lesmo 2", "Ascari", "Parabolica"):
        assert esperado in nombres, nombres
    assert nombres.count("Ascari") == 1  # las 3 curvas de Ascari se funden en un rotulo


def test_pianos_en_pixeles_solo_en_curva():
    """En el fotograma, el rojo de los pianos aparece en la curva y no en la recta."""
    g = rp.preparar_geometria(registro.construir_pista("italia"))
    s_curva = dict(g.hitos)["Parabolica"]
    # recta: el punto de la recta mas lejano a cualquier curva (radio muy alto)
    j_recta = int(np.argmax(np.convolve((g.radio > 3000).astype(float), np.ones(301), "same")))
    assert g.radio[j_recta] > 3000

    def rojos(s: float) -> int:
        vista = rp.vista_detalle(g, s, 4.0, 480, 270)
        img, _ = rp.renderizar(g, vista, rp.Opciones(arboles=False, vineta=False, grano=False))
        f = img.astype(int)
        return int(np.sum((f[..., 0] > 150) & (f[..., 1] < 70) & (f[..., 2] < 70)))

    assert rojos(s_curva) > 100
    assert rojos(float(g.s[j_recta])) == 0


def test_smoke_render_png_valido_1920x1080(tmp_path):
    """Genera un PNG valido de 1920x1080 con rotulos que no tocan la pista."""
    img, info = rp.renderizar_pista("italia", 1920, 1080)
    ruta = rp.guardar_png(img, tmp_path / "italia.png")
    with Image.open(ruta) as im:
        assert im.format == "PNG"
        assert im.size == (1920, 1080)
        assert im.mode == "RGB"
        arr = np.asarray(im)
    assert arr.std() > 10  # no es un fotograma plano
    verde = arr[..., 1].astype(int) - arr[..., 0].astype(int)
    assert (verde > 20).mean() > 0.3  # hay pasto
    nombres = [r["texto"] for r in info["rotulos"]]
    assert "Parabolica" in nombres and "Curva Grande" in nombres
    mask = info["mascara_pista"]
    for r in info["rotulos"]:
        x0, y0, x1, y1 = r["caja"]
        assert not mask[y0:y1, x0:x1].any(), r["texto"]


def test_render_es_determinista():
    """Con la misma semilla el render es identico byte a byte."""
    g = rp.preparar_geometria(registro.construir_pista("monaco"))
    v = rp.vista_detalle(g, 500.0, 3.0, 320, 180)
    a, _ = rp.renderizar(g, v, rp.Opciones(semilla=3))
    b, _ = rp.renderizar(g, v, rp.Opciones(semilla=3))
    assert np.array_equal(a, b)


def test_pistas_clave_y_detalles_definidos():
    """Las 6 pistas obligatorias existen y su curva de detalle esta en el registro."""
    for clave in rps.PISTAS_CLAVE:
        assert clave in CLAVES_24
        g = rp.preparar_geometria(registro.construir_pista(clave))
        assert rps.CURVA_DETALLE[clave] in dict(g.hitos), clave


def test_modo_urbano_monaco_sin_pasto_ni_gravilla(geoms):
    """Monaco se renderiza en modo urbano: grises urbanos, muros y pianos en curva."""
    assert rp.es_pista_urbana("monaco")
    assert not rp.es_pista_urbana("italia")

    img, info = rp.renderizar_pista("monaco", 640, 360, rotulos=False, titulo=False)
    assert info["urbano"] is True
    f = img.astype(int)
    # Sin pasto verde ni gravilla beige fuera de la pista/pianos en el entorno urbano.
    fuera = ~info["mascara_pista"]
    ff = f[fuera]
    verde = ff[:, 1] - ff[:, 0]
    assert (verde > 20).mean() == 0.0
    gravilla = (ff[:, 0] - ff[:, 2] > 28) & (ff[:, 1] > 110)
    assert gravilla.mean() == 0.0

    # Pianos rojos en Loews y muros claros visibles alrededor de la pista.
    g = geoms["monaco"]
    s_loews = dict(g.hitos)["Loews (horquilla)"]
    vista = rp.vista_detalle(g, s_loews, 5.0, 480, 270)
    det, _ = rp.renderizar(g, vista, rp.Opciones(vineta=False, grano=False))
    fd = det.astype(int)
    rojos = (fd[..., 0] > 150) & (fd[..., 1] < 70) & (fd[..., 2] < 70)
    assert rojos.sum() > 100
    # Muros de hormigon claros junto a la pista (tonos grises altos sin tinte).
    muros = (fd[..., 0] > 160) & (np.abs(fd[..., 0] - fd[..., 2]) < 15)
    assert muros.sum() > 200


def test_modo_urbano_reutilizable_en_otros_circuitos(geoms):
    """El modo urbano funciona para otros callejeros y se puede forzar por opcion."""
    for clave in ("azerbaiyan", "singapur", "las-vegas"):
        assert rp.es_pista_urbana(clave), clave

    g_it = geoms["italia"]
    v_it = rp.vista_ajustada(g_it, 320, 180, margen=(10, 10, 10, 10))
    img_urb, info_urb = rp.renderizar(g_it, v_it, rp.Opciones(urbano=True, grano=False))
    assert info_urb["urbano"] is True
    assert ((img_urb[..., 1].astype(int) - img_urb[..., 0].astype(int)) > 20).mean() == 0.0

    g_mo = geoms["monaco"]
    v_mo = rp.vista_ajustada(g_mo, 320, 180, margen=(10, 10, 10, 10))
    _, info_perm = rp.renderizar(g_mo, v_mo, rp.Opciones(urbano=False, grano=False))
    assert info_perm["urbano"] is False


def test_escapes_asfalto_con_textura_no_gris_plano(geoms):
    """Los escapes de asfalto (Eau Rouge) tienen textura a escala general y de detalle."""
    g = geoms["belgica"]
    s_eau = dict(g.hitos)["Eau Rouge"]
    for escala in (5.0, 1.0):
        vista = rp.vista_detalle(g, s_eau, escala, 480, 270)
        img, _ = rp.renderizar(g, vista, rp.Opciones(vineta=False, grano=False))
        campos = rp._campos(g, vista)
        i = campos["i"]
        lado = np.where(campos["lat"] >= 0, 1, -1)
        en_escape_asf = (
            (g.escape_tipo[i] == rp.TIPO_ESCAPE_ASFALTO)
            & (g.escape_lado[i] == lado)
            & (campos["d"] > g.semiancho + 2.0)
            & (campos["d"] < g.semiancho + g.escape_ancho[i] - 1.5)
        ).reshape(270, 480)
        assert en_escape_asf.sum() > 200, escala
        pix = img[en_escape_asf]
        assert float(pix.std()) > 4.0, (escala, float(pix.std()))
