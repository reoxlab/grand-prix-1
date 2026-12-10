# Tarea: revisión visual ronda 1 de las 18 pistas restantes del Grand Prix 1

## Contexto
Proyecto grand-prix-1 en /home/reox/reoxlab/proyectos/grand-prix-1, rama dev.
Ya existen los fotogramas de las 18 pistas restantes en out/frames/ (vista
completa <clave>.png + detalle <clave>-detalle.png, 36 PNG en total),
generados con render_pista.py y render_pistas.py. Las 6 pistas clave ya se
verificaron en rondas anteriores (ver out/INFORME-render-pistas.md).

Las 18 pistas: australia, china, japon, barein, arabia (urbano), miami,
canada, espana, hungria, paises-bajos, madrid (urbano, nuevo en
PISTAS_URBANAS), azerbaiyan (urbano), singapur (urbano), estados-unidos,
mexico, las-vegas (urbano), catar, abu-dabi.

## Qué hacer
1. Revisa visualmente los 36 fotogramas nuevos abriendo los PNG: compara con
   lo que debe verse (pasto con textura y franjas de siega, asfalto con
   textura, pianos rojo/blanco SOLO en curvas, escapes de gravilla/asfalto,
   líneas blancas en bordes, rótulos de curvas legibles sin tapar la pista,
   línea de meta a cuadros; en modo urbano: calles, edificios, muros
   continuos, sin pasto ni gravilla). Presta atención a: rótulos cortados o
   solapados, pianos en rectas, escapes de asfalto en gris plano, árboles en
   círculos perfectos, edificios invadiendo la pista, trazados
   irreconocibles, curvas sin piano donde debería haberlo, muros que no
   siguen la pista en modo urbano.
2. Anota cada defecto con pista, fotograma y descripción concreta en
   out/REVISION-18-ronda1.md.
3. Corrige el código (render_pista.py y/o render_pistas.py) para cada defecto
   que encuentres. Reglas: geometría y datos de las pistas INTACTOS (no
   cambies longitudes, curvas, radios ni semianchos del registro); toda
   función nueva o tocada va comentada en español; no toques nada fuera de
   este proyecto; no subas nada a ningún remoto; no instales nada con sudo.
4. Re-renderiza solo los fotogramas afectados y verifica que los defectos
   quedaron corregidos (reabre los PNG).
5. Corre los tests (.venv/bin/pytest -v) y déjalos en verde; si hace falta,
   añade pruebas para los defectos corregidos.
6. Haz commit en dev con el resultado de la revisión y las correcciones.
   Nunca push a main. No crees repos remotos.

## Verificación
Al terminar, actualiza out/INFORME-render-pistas.md con una sección de esta
ronda: qué se revisó, defectos encontrados y corregidos por pista, commits y
tests.

## Reglas
- Español en todo el código, docs y comentarios.
- Si algo se bloquea (un render no se ve bien tras 2-3 iteraciones, un aviso
  de riesgo), anótalo en el informe y sigue con el resto; no fuerces nada.
- No copies nada del Autódromo (privado): solo neuro_engine.registro_pistas.
