# Grand Prix 1 — la red aprende a correr

Proyecto público de Reox Lab (licencia MIT). Serie de videos largos: 64 IAs
aprenden a correr en circuitos de F1 con neuroevolución (red 5→6→2).
Especificación vigente: [SPEC.md](SPEC.md).

Este repositorio es código **nuevo**: no contiene nada del Autódromo (privado).
De neuro-engine (MIT) solo se reutiliza el registro de pistas
`neuro_engine.registro_pistas` (24 circuitos F1 2026, escala real 1:1,
polilínea central + semiancho 5,0 m).

## Contenido

| Archivo | Qué es |
|---|---|
| `render_pista.py` | Render cenital realista de una pista (pasto con siega, asfalto con goma, pianos rojo/blanco solo en curvas, escapes, meta a cuadros, sombras, viñeta, rótulos de curvas). Devuelve un arreglo RGB reutilizable en el simulador Pygame. |
| `render_pistas.py` | Genera los PNG 1920x1080 de las 24 pistas en `out/frames/`. |
| `registro.py` | Carga ligera del registro de pistas de neuro-engine. |
| `tests/` | Pruebas pytest (geometría intacta, pianos solo en curvas, smoke de render). |

## Uso

```bash
python3 -m venv --system-site-packages .venv
python3 -m pip --python .venv/bin/python install numba pytest   # numpy/scipy/matplotlib/Pillow del sistema
.venv/bin/python render_pistas.py --solo-clave    # 6 pistas obligatorias
.venv/bin/python render_pistas.py                 # las 24
.venv/bin/python -m pytest -q
```

Variable opcional: `NEURO_ENGINE_SRC` (ruta a `neuro-engine/src`; por defecto
la de Magi).

## Nota sobre el ancho de pista en los fotogramas

La geometría (trazo, longitud, radios, semiancho) nunca se modifica. En vistas
de circuito completo a 1920x1080 una pista de 10 m mide pocos píxeles, así que
el render ensancha **solo lo visual** (asfalto, líneas, pianos, escapes) un
factor `k` que se declara en la leyenda del fotograma. Los fotogramas
`*-detalle.png` están a escala real (5 px/m, `k = 1`).
