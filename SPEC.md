# SPEC — Grand Prix 1: la red aprende a correr v1.0.0

## Contexto

Vídeo 1 de la serie Grand Prix de Reox Lab. Reel fuente:
Instagram `https://www.instagram.com/reel/DgscqRjhjdJ/` de
**watchailearn** (@watchailearn), publicado 8 dic 2026,
verificado por navegador 8 dic 2026 13:08–13:13. Tema: 64
autos de IA con 5 sensores láser y evolución pura, de
estrellarse en la Curva 1 a completar el circuito de F1 en la
generación 18.

**Fecha: POR DEFINIR** (el 30 ene 2027 era tentativa; Francisco
8 dic 13:16 dijo «tal vez lo saquemos antes»).

**Rubro aparte (Francisco 8 dic 13:18): los cortos son videos de
carnada para el canal; los videos largos son otro rubro
diferente.** Este vídeo NO ocupa hueco en el calendario de
cortos (tabla maestra) ni en la cola de cortos (COLA.md); vive
en `~/workspace/reoxlab/videos-largos-youtube.md`. La fecha se
fija fuera del horario 19:00 de los cortos salvo que Francisco
diga lo contrario.

**Plan de la serie (decisión de Francisco 8 dic 2026 13:07):**
vídeo 1 con esta primera versión de redes neuronales y
entrenamiento como el reel, pero con las pistas de F1 ya
hechas; luego, poco a poco, más vídeos agregando física y
haciendo compleja la red neuronal. agy y Codex analizan la
pista, la red y la hoja de ruta (coordinador lanzado 8 dic
13:13); sus recomendaciones se incorporan a este SPEC cuando
lleguen.

Repo: `/home/rixuko/grand-prix-1` (rama `dev`, remoto `origin`
Gitea `fpena/grand-prix-1`, espejo GitHub `reoxlab/grand-prix-1`).
Todo en Skynet (agy en Skynet construye y renderiza directo;
el piloto a Magi se abandonó el 8 dic 2026).

## Restricción: El Autódromo sigue privado

El Autódromo (`/home/reox/reoxlab/proyectos/autodromo`, en
Magi) es un juego propietario y NUNCA público. Esta serie es
su cara pública (como el vídeo pong-ia): proyecto nuevo y
público. El vídeo puede usar el neuro-engine (licencia MIT,
proyecto aparte) y la geometría de las pistas (trazados
públicos de F1), pero NO el código propietario del juego. El
Autódromo tiene las 24 pistas de F1 hechas
(`src/autodromo/pistas.py`); la pista del vídeo 1 se elige por
recomendación de agy/Codex (debe ser aprendible en ~18
generaciones con 64 autos y 5 sensores, y reconocible para el
público; Mónaco es icónica pero el PPO del Autódromo se atoró
ahí, gen-034 no pasó el Paso 0 con 8/100).

## El régimen del reel (a reproducir y medir en el repo)

- 64 autos, 5 rayos láser en abanico desde el frente (toda la
  información que recibe el auto), sin saber qué es una pista
  ni cómo girar; al tocar un muro, eliminado.
- Supervivientes pasan su red a la siguiente generación con
  mutaciones aleatorias.
- Gen 1: caos (64/64 → 53/64 → 2/64 → 1/64 vivos). Gen 18:
  decenas de autos corren fluidos y completan vueltas; el
  líder a más de 200 km/h.
- BEST (fitness) del reel: 75 → 1.939 (Gen 2) → 10.668
  (Gen 18). Panel «NEURAL NET» en vivo del líder y minimapa
  de la pista.

**PROHIBIDO copiar las cifras del reel sin medirlas en el
repo.** Publicar solo cifras medidas: generaciones hasta la
primera vuelta completa, vivos por generación, mejor fitness
por generación, velocidad máxima del líder, arquitectura de
red y parámetros. Si la pista elegida no se aprende en ~18
generaciones, reportarlo con datos y ajustar el guion a lo
medido (no inflar).

## Entrega — FORMATO LARGO (cambio de Francisco 8 dic 13:16)

- **Vídeo largo de YouTube, NO el corto de 45 s.** Formato
  horizontal 16:9, duración larga (por definir con Francisco;
  NO 45,0 s, NO 1080×1920). **Narrado por Francisco, que
  aparece en cámara** (excepción a la regla de «sin narración
  genérica»: aquí la narración es suya, no genérica).
- El corto de 45 s (9:16) del esqueleto maestro NO aplica a
  este vídeo; la estructura larga se define con él cuando se
  grabe (historia del entrenamiento: caos Gen 1 → vueltas
  Gen 18, con su explicación de la red, los sensores y la
  evolución).
- Archivo de entrega: `out/grand-prix-1-largo-v100.mp4`
  (nombre y resolución por confirmar con el formato largo).
- Español, unidades SI (km/h, m, s).
- Sin leyenda de crédito al autor original en el vídeo.
- Toda función nueva o tocada lleva comentario/docstring en
  español.
- Tests en verde (pytest del proyecto).
- Sin leyenda de crédito al autor original en el vídeo.
- Toda función nueva o tocada lleva comentario/docstring en
  español.
- Tests en verde (pytest del proyecto).
- Commit en `dev` + push a `origin/dev`. Informe con HEAD, tests,
  md5 del vídeo y números medidos.

## Esqueleto (NO aplica el maestro de 45 s; estructura larga por definir con Francisco)

Capas fijas: logo v2 (gráfico, no solo texto) en cabecera desde el
fotograma 0 junto a `REOX LAB`; pastilla «Simulado con Python»
bajo la cabecera (y ≈ 130–200); simulación a cuadro completo 9:16,
paneles grandes, sin aire vacío; música CC0; zonas seguras libres.

1. **0–3 s — Gancho:** los 64 autos YA arrancando desde el
   fotograma 0, con la pregunta en grande encima (1 línea):
   «¿Aprenden a correr solos?». Cero código. Nada de portada
   estática.
2. **3–10 s — Referencia:** Gen 1, el caos en la Curva 1
   (vivos cayendo de 64 a 1); se señalan los 5 sensores láser
   del auto destacado.
3. **10–20 s — Cambio:** la evolución acelerada (SPEEDUP), mismo
   encuadre; los autos empiezan a pasar las curvas en S.
4. **20–24 s — Núcleo técnico:** sobre la simulación, fragmento
   FIJO de 1–6 líneas clave, letra grande, del código real de
   la red (los 5 sensores → dirección y aceleración). El archivo
   completo queda en el repo y enlazado en la descripción.
5. **24–36 s — Contraste:** Gen 1 contra Gen 18, misma pista y
   misma escala; se señala dónde divergen (de chocar en la
   primera curva a completar vueltas).
6. **36–42 s — Veredicto:** se responde la pregunta inicial con
   las cifras medidas: generación de la primera vuelta
   completa, mejor fitness, velocidad máxima del líder. Nadie
   programó las líneas de carrera: evolucionaron desde cero.
7. **42–45 s — Tarjeta final (3 s, diseño único):** fondo vino
   `#80001E`, «¡Suscríbete!» en dorado, lema «Ciencia y
   tecnología sin humo» en blanco, `@reoxlab` en dorado. Solo
   al final.

## Render

Python (pygame + numpy) con el venv del proyecto en Skynet.
Vista cenital del circuito (asfalto oscuro, bordes rojos y
blancos, salida/meta a cuadros), 64 monoplazas de colores, 5
rayos láser por auto destacado, tablero con GEN / ALIVE /
SPEED / LAP / BEST, panel de la red neuronal en vivo y
minimapa de la pista. Añadir tests: duración 45,0 s; 1080×1920;
30 fps; pista de audio presente; primer fotograma con los autos
arrancando (no portada); tarjeta final solo en los últimos 3 s;
las cifras del vídeo verifican contra la corrida del repo.

## Verificación antes de entregar

- `ffprobe`: 1080×1920, 30 fps, 45,0 s, pista de audio presente.
- Fotogramas leídos: t≈0 (gancho arrancando), t≈22 (núcleo
  técnico), t≈39 (veredicto), t≈43,5 (tarjeta).
- `md5sum` del vídeo anotado en el informe.
- `git log --oneline -3` y `git status` limpio tras el push;
  HEAD = origin/dev.
- Publicación: solo YouTube largo por ahora (las 5 redes y los
  crons se definen cuando se fije el formato y la fecha; el
  corto de 45 s como teaser es decisión pendiente de
  Francisco).
