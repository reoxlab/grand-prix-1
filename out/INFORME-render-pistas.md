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

- Integrar `render_pista.py` dentro del simulador Pygame y la generación de vídeo largo del `SPEC.md` (siguiente fase del proyecto).

---

## Ronda 3 — Revisión visual de las 18 pistas restantes (`out/REVISION-18-ronda1.md`)

### Qué se revisó

Se inspeccionaron visualmente los 36 fotogramas nuevos en `out/frames/` (vista completa 1920×1080 + vista de detalle a 5 px/m) de las 18 pistas restantes del calendario: `australia`, `china`, `japon`, `barein`, `arabia` (urbano), `miami`, `canada`, `espana`, `hungria`, `paises-bajos`, `madrid` (urbano, añadido a `PISTAS_URBANAS`), `azerbaiyan` (urbano), `singapur` (urbano), `estados-unidos`, `mexico`, `las-vegas` (urbano), `catar` y `abu-dabi`.

Las pistas urbanas (`arabia`, `madrid`, `azerbaiyan`, `singapur`, `las-vegas`) y los escapes de asfalto (`barein` Curva 5, `canada` Curva 11) se verificaron sin pasto/gravilla ni gris plano, con muros continuos y sin edificios invadiendo la pista.

### Defectos encontrados y corregidos

1. **Rótulo protagonista ausente en detalle (`miami-detalle.png`, `azerbaiyan-detalle.png`) y rótulos con ancla fuera de pantalla (`barein-detalle.png`, `espana-detalle.png`, `paises-bajos-detalle.png`, `singapur-detalle.png`, `estados-unidos-detalle.png`, `las-vegas-detalle.png`)**:
   - En `render_pista.py` (`_agrupar_hitos_con_miembros`, `dibujar_rotulos`), cuando un complejo multi-hito tiene su punto medio `s_medio` fuera de una vista de detalle (`Chicane` en Miami, `Castillo` en Azerbaiyán), ahora se ancla en el vértice visible más centrado (`Chicane (T14)` y `Castillo (T8)`). Si ningún vértice del grupo cae dentro del fotograma, se omite el rótulo para evitar textos pegados al borde o junto a la escala (`Hugenholtz` sobre `50 m` en Países Bajos, `Curva 3` en el margen superior de Las Vegas, `Curva 2` en Baréin/EE. UU., `Curva 12` en España/Singapur).
2. **Rótulos de complejos separados apuntando a una recta (`japon.png`, `espana.png`)**:
   - `agrupar_hitos` incorpora `max_salto_m = 320.0` m: mantiene agrupados los complejos reales (`Ascari`, `S Curves`, `Caracol`, `Chicane`, `Castillo`, etc.) pero evita fusionar curvas homónimas separadas ~500 m (`First Curve` T1/T2 en Japón y `New Holland` T13/T14 en España), colocando cada rótulo sobre su curva correspondiente.
3. **Cortes rectos en guillotina y muescas en escapes de gravilla (`japon`, `canada`, `miami` y pistas permanentes con curvas opuestas solapadas)**:
   - `GeometriaPista`, `preparar_geometria`, `_dibujar_muros_urbanos` y `renderizar` calculan e interpolan los perfiles de escape de forma independiente por lado (`escape_izq_ancho`/`escape_izq_tipo` y `escape_der_ancho`/`escape_der_tipo`), con unión suave en solapes del mismo lado, eliminando los cortes abruptos en `Casio Triangle` / `130R` (`japon`, `japon-detalle.png`), `Muro de los Campeones` (`canada-detalle.png`), `mexico-detalle.png` y la muesca en V de `Chicane` (`miami-detalle.png`).
4. **Costura discontinua en las franjas de siega del pasto (`*-detalle.png` de las 13 pistas permanentes revisadas)**:
   - Se eliminó el salto discontinuo `fase_s = np.floor(s_u / 140.0) % 2` en `_fondo_permanente`, dejando franjas continuas en todo el circuito (incluidos `s = 0` y `s = 140`).

### Resumen de cambios por pista (re-renderizados y verificados)

- **`miami` (`miami.png`, `miami-detalle.png`)**: reaparece el rótulo `Chicane` sobre T14, se suaviza el perfil de gravilla entre curvas y desaparece la costura de siega.
- **`azerbaiyan` (`azerbaiyan-detalle.png`)**: reaparece el rótulo `Castillo` sobre T8.
- **`japon` (`japon.png`, `japon-detalle.png`)**: `First Curve` se muestra sobre T1 y T2 (no en mitad de la recta), los escapes de `Casio Triangle` y `130R` se estrechan suavemente sin corte en guillotina y la siega es continua.
- **`espana` (`espana.png`, `espana-detalle.png`)**: `New Holland` se muestra sobre T13 y T14, se omite el rótulo fuera de cuadro `Curva 12` en detalle y la siega es continua.
- **`canada` (`canada.png`, `canada-detalle.png`)**: desaparece el corte abrupto de gravilla en `Muro de los Campeones` y la costura de siega.
- **`barein`, `paises-bajos`, `estados-unidos`, `singapur`, `las-vegas` (vistas de detalle)**: omitidos los rótulos cuyas anclas quedaban fuera del cuadro (`Curva 2`, `Hugenholtz`, `Curva 12`, `Curva 3`) y corregida la siega en los permanentes.
- **`australia`, `china`, `hungria`, `mexico`, `catar`, `abu-dabi` (vistas general y detalle)**: corregida la continuidad de la siega y los solapes de escape por lado (p. ej. `mexico-detalle.png`).
- **`arabia` (`arabia.png`, `arabia-detalle.png`), `madrid` (`madrid.png`, `madrid-detalle.png`)**: sin defectos tras añadir `madrid` a `PISTAS_URBANAS`.

### Commits en `dev` (ronda 3)

- Commits previos en `dev`: `b625a41`, `bb62c80`, `6ce6a81`, `f7aeb88`, `b5340cb`.
- Commit de esta ronda en `dev`: revisión visual de las 18 pistas restantes (`out/REVISION-18-ronda1.md`), incorporación de `madrid` en `PISTAS_URBANAS`, definición de `CURVA_DETALLE` para las 24 pistas en `render_pistas.py`, correcciones en `render_pista.py`, 4 nuevas pruebas de regresión en `tests/test_render_pista.py` y actualización de este informe.

### Tests (`pytest`)

Se añadieron 4 pruebas de regresión en `tests/test_render_pista.py` (`test_rotulos_detalle_curva_protagonista_y_sin_anclas_fuera`, `test_agrupar_hitos_no_fusiona_rectas_largas`, `test_escapes_por_lado_sin_corte_guillotina`, `test_siega_continua_sin_salto_de_fase`) a las 12 existentes.

Ejecución de `.venv/bin/pytest -v` tras los últimos cambios: **16/16 en verde** (`16 passed in 64.97s`).
