# Revisión visual ronda 1 — 18 pistas restantes (Grand Prix 1)

Se revisaron visualmente los 36 fotogramas PNG en `out/frames/` (vista completa 1920×1080 + vista de detalle a 5 px/m) de las 18 pistas restantes del calendario: `australia`, `china`, `japon`, `barein`, `arabia` (urbano), `miami`, `canada`, `espana`, `hungria`, `paises-bajos`, `madrid` (urbano), `azerbaiyan` (urbano), `singapur` (urbano), `estados-unidos`, `mexico`, `las-vegas` (urbano), `catar` y `abu-dabi`.

## Lo que se ve bien en la revisión base

- **Modo urbano (`arabia`, `madrid`, `azerbaiyan`, `singapur`, `las-vegas`)**: las 5 pistas callejeras muestran trama urbana gris con calles, manzanas, edificios con sombras direccionales, escapatorias pavimentadas compactas y muros continuos de hormigón que siguen el trazo, sin pasto verde ni gravilla y sin edificios invadiendo la pista.
- **Escapes de asfalto (`barein` Curva 5, `canada` Curva 11)**: muestran textura multi-escala (no gris plano).
- **Arboleda y pianos**: las copas de árboles tienen contornos orgánicos suavizados y los pianos rojo/blanco aparecen en curvas (sin pianos en rectas).

---

## Defectos encontrados

### 1. Rótulo principal ausente en fotogramas de detalle (`miami-detalle.png`, `azerbaiyan-detalle.png`)
- **Pistas / fotogramas**:
  - `miami` — `out/frames/miami-detalle.png` (centrado en `Chicane (T14)`).
  - `azerbaiyan` — `out/frames/azerbaiyan-detalle.png` (centrado en `Castillo (T8)`).
- **Descripción**: en ambos acercamientos de detalle, el rótulo de la curva protagonista sobre la que está centrada la cámara (`Chicane` en Miami y `Castillo` en Bakú) no aparece en el fotograma (solo se muestran rótulos vecinos como `Curva 13` o `Curva 7`).
- **Causa**: `agrupar_hitos` agrupa los hitos consecutivos con igual nombre corto (`Chicane (T14..T16)` y `Castillo (T8..T12)`) en un único punto medio `s_medio`. A escala de detalle (5 px/m, ventana de 384 × 216 m), ese `s_medio` cae fuera del fotograma aunque la curva principal (`T14` / `T8`) esté justo en el centro `(960, 540)`.

### 2. Rótulos con ancla fuera de pantalla pegados al borde o a la escala (`barein-detalle.png`, `espana-detalle.png`, `paises-bajos-detalle.png`, `singapur-detalle.png`, `estados-unidos-detalle.png`, `las-vegas-detalle.png`)
- **Pistas / fotogramas**:
  - `barein` — `out/frames/barein-detalle.png` (`Curva 2`, ancla fuera por abajo en `v = 1158`).
  - `espana` — `out/frames/espana-detalle.png` (`Curva 12`, ancla fuera por abajo en `v = 1185`).
  - `paises-bajos` — `out/frames/paises-bajos-detalle.png` (`Hugenholtz`, ancla fuera por abajo-izquierda en `u = -70, v = 1087`).
  - `singapur` — `out/frames/singapur-detalle.png` (`Curva 12`, ancla fuera por la derecha en `u = 1940`).
  - `estados-unidos` — `out/frames/estados-unidos-detalle.png` (`Curva 2`, ancla fuera por abajo en `v = 1160`).
  - `las-vegas` — `out/frames/las-vegas-detalle.png` (`Curva 3`, ancla fuera por arriba en `v = -18`).
- **Descripción**: `dibujar_rotulos` intenta colocar rótulos cuya curva queda fuera del encuadre; el texto acaba forzado contra el borde de la imagen con una línea guía que sale de pantalla (en `las-vegas-detalle.png` `Curva 3` roza el margen superior y en `paises-bajos-detalle.png` `Hugenholtz` queda justo encima del rótulo `50 m` de la barra de escala).

### 3. Rótulos de complejos con gran separación colocados en mitad de una recta (`japon.png`, `espana.png`)
- **Pistas / fotogramas**:
  - `japon` — `out/frames/japon.png` (`First Curve`).
  - `espana` — `out/frames/espana.png` (`New Holland`).
- **Descripción**: `First Curve (T1)` (s=1582 m) y `First Curve (T2)` (s=2080 m) en Suzuka están separados 497 m por una recta intermedia, y `New Holland (T13)` (s=3936 m) y `New Holland (T14)` (s=4482 m) en Barcelona están separados 546 m. Al fusionarlos sin límite de distancia, `agrupar_hitos` sitúa el rótulo en el punto medio, apuntando al centro de la recta en lugar de a las curvas. (Los complejos reales enlazados como `Ascari`, `S Curves` o `Caracol` tienen saltos consecutivos ≤ 268 m.)

### 4. Cortes rectos en guillotina y muescas en escapes de gravilla (`japon.png`, `japon-detalle.png`, `canada-detalle.png`, `miami-detalle.png` y otras permanentes con curvas opuestas cercanas)
- **Pistas / fotogramas**:
  - `japon` — `out/frames/japon.png` y `out/frames/japon-detalle.png` (transición entre `Casio Triangle` y `130R`, además de `S Curves` / `Dunlop`).
  - `canada` — `out/frames/canada-detalle.png` (parte inferior entre las dos curvas opuestas de `Muro de los Campeones`).
  - `miami` — `out/frames/miami-detalle.png` (borde inferior entre curvas consecutivas del mismo lado en `Chicane`, donde se aprecia una muesca en V).
- **Descripción**: al almacenar un único perfil `escape_ancho` y `escape_lado` por muestra `s`, cuando el escape de salida de una curva se solapa con el de entrada de una curva en sentido contrario, el cambio de signo de `escape_lado` trunca ambos lechos de gravilla con un corte recto abrupto (efecto guillotina) en lugar de estrechar cada lado suavemente hasta cero. Asimismo, el máximo puntual entre escapes consecutivos del mismo lado produce muescas angulosas en V.

### 5. Costura recta discontinua en las franjas de siega del pasto (`*-detalle.png` de pistas permanentes)
- **Pistas / fotogramas**: todas las vistas de detalle de circuito permanente (`australia-detalle.png`, `china-detalle.png`, `japon-detalle.png`, `barein-detalle.png`, `miami-detalle.png`, `canada-detalle.png`, `espana-detalle.png`, `hungria-detalle.png`, `paises-bajos-detalle.png`, `estados-unidos-detalle.png`, `mexico-detalle.png`, `catar-detalle.png`, `abu-dabi-detalle.png`), especialmente visible en las entradas a curva 1 (`china-detalle.png`, `barein-detalle.png`, `hungria-detalle.png`, `paises-bajos-detalle.png`, `estados-unidos-detalle.png`, `catar-detalle.png`).
- **Descripción**: se observa una línea recta transversal muy marcada donde las franjas de siega cambian de fase bruscamente.
- **Causa**: `fase_s = np.floor(s_u / 140.0) % 2` en `_fondo_permanente` introduce un salto discontinuo cada 140 unidades de pista y un salto adicional en el cierre `s = 0`.

---

## Notas adicionales de verificación (no son defectos del render)
- `canada` (`Curva 12`, s=3721 m): en el registro corresponde a un quiebro muy suave de ~4,1° en la recta trasera (`giro < GIRO_MIN_CURVA_DEG = 6.0°`), por lo que no lleva piano ni escape, manteniendo la regla de no colocar pianos en tramos prácticamente rectos.
- Geometría, longitudes, radios, semianchos y hitos del registro `neuro_engine.registro_pistas` permanecen intactos.
