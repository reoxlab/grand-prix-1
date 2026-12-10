# Informe — Render realista de pistas (Grand Prix 1, ronda 2)

## Qué se hizo

Se corrigieron los 3 defectos reportados en la revisión visual sobre `render_pista.py`, manteniendo intactos la geometría, las longitudes, los hitos de curvas y el semiancho del registro `neuro_engine.registro_pistas`:

1. **Defecto 1 (grave) — Modo urbano reutilizable (`PISTAS_URBANAS`, `Opciones.urbano`, `es_pista_urbana`, `_fondo_urbano`, `_dibujar_muros_urbanos`)**:
   - Se añadió la detección automática de circuitos callejeros en `PISTAS_URBANAS` (`monaco`, `azerbaiyan`, `singapur`, `las-vegas`, `arabia`) y la opción `Opciones(urbano=bool | None)` para forzar o reutilizar el modo urbano en cualquier circuito del registro.
   - `_fondo_urbano` genera un entorno en tonos grises urbanos (calles y avenidas escalonadas en T para evitar tablero uniforme, aceras, patios y edificios con distintas alturas, parapetos y sombras solares direccionales), sin pasto verde ni gravilla. Los edificios verifican centro y 4 esquinas contra `geom.arbol` para no invadir la pista ni quedar cortados.
   - `_dibujar_muros_urbanos` sustituye los escapes de gravilla por escapatorias pavimentadas compactas (suavizadas por lado con filtro gaussiano para evitar escalones en cambios de dirección como Loews y Mirabeau Bas) y un muro continuo de hormigón con juntas cada 4 m y sombra exterior, conservando intactos los pianos rojo/blanco en curvas y las líneas blancas continuas.

2. **Defecto 2 — Textura en escapes de asfalto (`_textura_asfalto`)**:
   - Se extrajo la función compartida `_textura_asfalto` con ruido multi-escala (macro `fbm` a 24 m para que sea visible en vistas de circuito completo, parches longitudinales, vetas y grano fino `fbm` a 0,9 m más grano por píxel opcional).
   - Se aplicó tanto al asfalto principal de pista como a `TIPO_ESCAPE_ASFALTO` (y a los arcenes/escapatorias urbanas), eliminando el gris plano en vistas generales y de detalle.

3. **Defecto 3 (menor) — Arboleda orgánica (`copas_arboles`, `_fondo_permanente`)**:
   - Se amplió la variación de radios de copa, se añadió perturbación orgánica del contorno para romper los círculos perfectos, borde difuminado con `smoothstep` y detalle foliar multi-escala con `fbm`.

## Qué cambió en cada pista clave

Todos los fotogramas clave (1920×1080, vista completa + vista detalle a 5 px/m) fueron re-renderizados en `out/frames/` e inspeccionados visualmente:

- **Mónaco (`monaco.png`, `monaco-detalle.png`)**: pasó de pasto verde y gravilla a entorno urbano gris con manzanas, calles, edificios con sombra, escapatorias pavimentadas compactas y muros continuos de hormigón rodeando la pista y la horquilla de Loews, manteniendo pianos rojo/blanco y líneas blancas.
- **Austria (`austria.png`, `austria-detalle.png`)**: el escape de asfalto de la Curva 2 dejó de verse como mancha gris plana y ahora muestra textura de asfalto con variación y grano; la arboleda en Remus tiene bordes suaves y formas irregulares.
- **Bélgica (`belgica.png`, `belgica-detalle.png`)**: el escape de asfalto de Eau Rouge muestra textura multi-escala coherente con el asfalto de pista tanto en vista general como en el acercamiento de detalle, manteniendo la transición limpia hacia Raidillon.
- **Italia (`italia.png`, `italia-detalle.png`)**: el escape de asfalto de Curva Grande ahora presenta textura realista sin gris plano y la arboleda circundante muestra copas orgánicas suavizadas.
- **Gran Bretaña (`gran-bretana.png`, `gran-bretana-detalle.png`)** y **Brasil (`brasil.png`, `brasil-detalle.png`)**: re-renderizadas con la arboleda orgánica suavizada, manteniendo intactos pasto con siega, gravilla, pianos, líneas y rótulos.

## Commits en `dev`

- `b625a41` — Proyecto grand-prix-1: repo base (MIT), SPEC, PROMPT y registro de pistas (ronda 1).
- `bb62c80` — Render cenital realista de pistas, script de fotogramas y tests (ronda 1).
- `6ce6a81` — Modo urbano reutilizable, textura en escapes de asfalto y arboleda organica (ronda 2: `render_pista.py` y `tests/test_render_pista.py`).
- Commit siguiente en `dev`: incorporación de este informe (`out/INFORME-render-pistas.md`).

## Tests (`pytest`)

Se añadieron 3 pruebas en `tests/test_render_pista.py` (`test_modo_urbano_monaco_sin_pasto_ni_gravilla`, `test_modo_urbano_reutilizable_en_otros_circuitos`, `test_escapes_asfalto_con_textura_no_gris_plano`) a las 9 existentes.

Ejecución de `.venv/bin/pytest -v` tras el último cambio de código: **12/12 en verde** (`12 passed in 48.71s`), verificando geometría intacta, hitos del registro, pianos solo en curvas, escapes exteriores, rótulos de Monza, determinismo, ausencia de pasto/gravilla en Mónaco urbano, reutilización de `Opciones(urbano=...)` y desviación estándar no plana en el escape de asfalto de Eau Rouge a escala 5,0 y 1,0 px/m.

## Qué quedó pendiente

- Renderizar el resto de las 24 pistas del calendario si se requieren en `out/frames/` (solo se re-renderizaron las 6 pistas clave obligatorias en esta ronda).
- Integrar `render_pista.py` dentro del simulador Pygame y la generación de vídeo largo del `SPEC.md` (siguiente fase del proyecto).
