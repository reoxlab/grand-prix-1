"""Carga ligera de ``neuro_engine.registro_pistas`` (MIT) para Grand Prix 1.

Es el UNICO punto del proyecto que toca neuro-engine: de el solo se
reutiliza el registro de las 24 pistas de F1 (geometria de datos, escala
real 1:1). No se copia nada del Autodromo (privado).

Por que existe: ``import neuro_engine`` ejecuta el ``__init__`` del
paquete, que arrastra modulos de entrenamiento y ambientes que este
proyecto no necesita (y, en Magi, uno de ellos puede no ser legible por
este usuario). Aqui se registra un paquete "hueco" ``neuro_engine`` que
apunta al directorio de fuentes, de modo que solo se importan los
modulos que ``registro_pistas`` necesita de verdad (pista, rayos,
pistas_f1_a/b/c, clima_pistas).

Tambien se evita escribir fuera del proyecto: no se genera bytecode
junto a neuro-engine y la cache de Numba va a ``.cache/numba``.
"""

from __future__ import annotations

import os
import sys
import types
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent
"""Directorio raiz del proyecto grand-prix-1."""

FUENTES_NEURO_ENGINE_DEFECTO = Path(
    "/home/reox/reoxlab/proyectos/neuro-engine/src"
)
"""Ruta por defecto de las fuentes de neuro-engine (sobrescribible con la
variable de entorno ``NEURO_ENGINE_SRC``)."""


def _ruta_fuentes() -> Path:
    """Devuelve el directorio ``src`` de neuro-engine.

    Returns:
        Ruta tomada de ``NEURO_ENGINE_SRC`` si existe esa variable, o la
        ruta por defecto de Magi.
    """
    return Path(os.environ.get("NEURO_ENGINE_SRC", FUENTES_NEURO_ENGINE_DEFECTO))


def cargar_registro() -> Any:
    """Importa y devuelve el modulo ``neuro_engine.registro_pistas``.

    Si el paquete completo ya esta importado (por ejemplo dentro de otro
    proceso de neuro-engine) se reutiliza tal cual. Si no, se instala un
    paquete hueco para saltarse el ``__init__`` (ver docstring del modulo).

    Returns:
        El modulo ``registro_pistas`` con ``pista_por_nombre``,
        ``ORDEN_CALENDARIO``, ``REGISTRO_PISTAS``, etc.

    Raises:
        FileNotFoundError: Si no se encuentra el directorio de fuentes.
    """
    ya = sys.modules.get("neuro_engine.registro_pistas")
    if ya is not None:
        return ya
    # Sin bytecode ni cache de Numba fuera del proyecto.
    sys.dont_write_bytecode = True
    os.environ.setdefault("NUMBA_CACHE_DIR", str(RAIZ / ".cache" / "numba"))
    fuentes = _ruta_fuentes() / "neuro_engine"
    if not fuentes.is_dir():
        raise FileNotFoundError(f"no existe neuro_engine en {fuentes}")
    if "neuro_engine" not in sys.modules:
        hueco = types.ModuleType("neuro_engine")
        hueco.__path__ = [str(fuentes)]  # type: ignore[attr-defined]
        sys.modules["neuro_engine"] = hueco
    from neuro_engine import registro_pistas  # noqa: E402

    return registro_pistas


def construir_pista(clave: str, semiancho: float = 5.0) -> Any:
    """Construye una :class:`Pista` del registro por su clave.

    Args:
        clave: Clave de la pista (``"italia"``, ``"monaco"``, ...).
        semiancho: Semiancho en metros (por defecto 5,0 m, el del registro).

    Returns:
        La ``Pista`` de neuro-engine, con ``centro``, ``acumulado``,
        ``longitud_total``, ``semiancho`` y ``curvas_<clave>``.
    """
    return cargar_registro().pista_por_nombre(clave, semiancho=semiancho)


def curvas_de(pista: Any) -> tuple[tuple[str, float], ...]:
    """Devuelve los hitos ``(nombre, s)`` de las curvas de una pista.

    Args:
        pista: ``Pista`` construida con :func:`construir_pista`.

    Returns:
        Tupla de ``(nombre, s_metros)`` tal cual la declara el registro
        (atributo ``curvas_<clave>`` con guiones convertidos a ``_``).
    """
    clave = getattr(pista, "clave_pista")
    return tuple(getattr(pista, "curvas_" + clave.replace("-", "_")))
