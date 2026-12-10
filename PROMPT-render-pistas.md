# Tarea: render realista de las pistas del Grand Prix 1 (Monza y resto)

## Contexto
- Serie Grand Prix: videos largos narrados de Reox Lab (YouTube, 1920x1080,
  30 fps, 10-12 min). Video 1: Monza, 64 IAs, neuroevolucion, red 5 a 6 a 2
  (50 parametros). SPEC vigente: /home/rixuko/grand-prix-1-SPEC.md (aprobado
  por Francisco 8 dic 2026). Analisis: /home/rixuko/analisis-grandprix-codex.md,
  /home/rixuko/analisis-grandprix-codex-seccion4-largo.md,
  /home/rixuko/analisis-grandprix-agy.md.
- Las pistas son DATOS, no dibujos: la geometria vive en
  neuro_engine.registro_pistas (MIT, 24 pistas F1 calendario 2026, escala
  real 1:1, polilinea central + semiancho 5,0 m). Esta en
  /home/reox/reoxlab/proyectos/neuro-engine/src/neuro_engine/ ; se importa con
  PYTHONPATH=/home/reox/reoxlab/proyectos/neuro-engine/src. Verificado:
  /home/rixuko/medir-pistas-grandprix.py corre y lista las 24.
- NO EXISTE aun ningun render ni simulador del Grand Prix. Hay que CREARLO:
  proyecto nuevo publico `grand-prix-1`, licencia MIT.
- PROHIBIDO: copiar codigo del Autodromo (privado, nunca publico): nada de
  vista.py, juego.py, competicion.py, ui.py ni derivados. Solo se reutiliza
  neuro_engine.registro_pistas (MIT). El render y el simulador son codigo nuevo.
- Fisica y datos de cada circuito INTACTOS: solo se mejora lo visual. No cambies
  longitudes, curvas, radios ni semianchos.

## Que construir
1. Repo local en /home/reox/reoxlab/proyectos/grand-prix-1 : git init, rama
   `dev`, LICENSE MIT, README.md, copia del SPEC como SPEC.md. Commits en
   `dev`. NUNCA push a `main`. NO crees repos remotos (ni Gitea ni GitHub).
2. Modulo `render_pista.py` (nuevo): render cenital 1920x1080 de una pista dada
   su clave (italia, austria, monaco, ...), a partir de `Pista.centro` y su
   semiancho. Debe verse lo mas realista posible:
   - Pasto: verde con textura de ruido sutil, franjas de corte alternas
     (efecto de siega, bandas claras/oscuras), variacion de tono por zonas,
     mas oscuro lejos de la pista.
   - Asfalto: gris oscuro con textura sutil de ruido, linea blanca continua
     en ambos bordes, oscurecimiento de la trazada (goma) en el centro.
   - Pianos rojo/blanco: SOLO en las curvas (detectar por curvatura/radio,
     no en rectas): bloques alternos rojo y blanco siguiendo el borde
     exterior de cada curva (y el interior donde aplique), ancho aprox. 1 m.
   - Escapes: zonas de asfalto claro o gravilla en las salidas de las curvas.
   - Linea de meta a cuadros en s=0. Rotulos con los nombres de las curvas
     de Monza (Curva Grande, Lesmo 1/2, Ascari, Parabolica, etc.) donde
     quepan sin tapar la pista.
   - Sombras suaves: sombra difusa de la pista sobre el pasto, vineta ligera
     en los bordes del fotograma.
   - Sin coches en esta tarea: solo la pista (un punto de prueba opcional
     para escala).
3. Script `render_pistas.py`: renderiza fotogramas PNG de las 24 pistas a
   1920x1080 en `out/frames/` (minimo obligatorio: italia, austria, monaco,
   gran-bretana, belgica, brasil). Cada PNG con el nombre de la pista.
4. Tests pytest en `tests/`: la geometria no cambia (longitud y curvas
   iguales antes/des pues), los pianos solo aparecen en curvas (radio por
   debajo de un umbral), smoke de render (genera un PNG valido 1920x1080).
   Todos en verde.
5. Toda funcion nueva o tocada va comentada en espanol: que hace, parametros,
   que devuelve, lo no obvio. Sin excepciones.

## Herramientas
- Python 3 del sistema en Magi: numpy 2.5.5, matplotlib 3.10.7, numba 0.68.1
  instalados. Pygame NO esta instalado: si lo necesitas,
  `pip install --user pygame` (sin sudo). Si prefieres Matplotlib para los
  fotogramas, adelante, pero el render debe poder reutilizarse luego en el
  simulador Pygame del SPEC.
- Trabaja solo dentro de /home/reox/reoxlab/proyectos/grand-prix-1
  (escritura) y lee neuro-engine y los analisis. No toques nada fuera de ahi.
  No subas nada a ningun remoto. No instales nada con sudo.

## Verificacion
- Renderiza los fotogramas y revisalos tu mismo abriendo los PNG: compara
  con fotos cenitales reales de Monza (curvas, pianos, pasto). Itera hasta
  que se vean realistas: si el pasto se ve plano, anade textura; si los
  pianos no se distinguen, ajusta tamano y contraste; si la pista se ve como
  una cinta sin volumen, trabaja bordes y sombras.
- Al terminar, deja un informe corto en `out/INFORME-render-pistas.md`: que se
  hizo, que cambio en cada pista clave, commits, y que quedo pendiente.
- No te encargues de Graphify; eso lo hace el coordinador despues.

## Reglas
- Espanol en todo el codigo, docs y comentarios.
- No inventes datos de las pistas: usa el registro.
- Si algo se bloquea (falta un dato, el render no se ve bien tras 2-3
  iteraciones, un aviso de riesgo), anotalo en el informe y sigue con el
  resto; no fuerces nada.
