# Módulo: monte_carlo — utilidades de simulación Monte Carlo
"""
Este módulo implementa un algoritmo de Monte Carlo genérico para estimar
probabilidades de coincidencia de palabras clave en un texto. Está pensado
para complementar el filtro rápido de relevancia del pipeline cuando se desea
una estimación basada en muestreo aleatorio.

Qué hace:
- Toma un texto (p. ej., título + abstract) y un conjunto de palabras clave.
- Realiza N simulaciones (trials) seleccionando aleatoriamente ventanas de
  tokens (sample_size) dentro del texto.
- En cada simulación, verifica si en la ventana aparece alguna palabra clave.
- Devuelve la probabilidad estimada de coincidencia: éxitos / N.

Cómo funciona (intuición Monte Carlo):
- En lugar de analizar determinísticamente todo el texto, se aproximan las
  probabilidades mediante muestreos aleatorios repetidos.
- Al aumentar el número de simulaciones, la estimación converge al valor
  real con alta probabilidad (Ley de los Grandes Números).

Notas:
- La coincidencia se hace sobre tokens normalizados (minúsculas, sin acentos).
- Por defecto, se usa coincidencia exacta de token. Se puede ajustar a
  coincidencia por subcadena si se desea.
"""
from __future__ import annotations

import random
import unicodedata
import re
from typing import List, Callable


def _normalize_text(text: str) -> str:
    t = (text or "").strip().lower()
    # elimina acentos
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode("ascii")
    # deja solo letras/numeros/espacios
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tokenize(text: str) -> List[str]:
    t = _normalize_text(text)
    return [tok for tok in t.split() if tok]


def _default_match(token: str, keyword: str) -> bool:
    """Coincidencia exacta de token; ambas entradas deben venir normalizadas."""
    return token == keyword


def estimate_keyword_match_probability(
    text: str,
    keywords: List[str],
    trials: int = 1000,
    sample_size: int = 8,
    seed: int | None = None,
    match_fn: Callable[[str, str], bool] | None = None,
) -> float:
    """
    Estima la probabilidad de que una ventana aleatoria de `sample_size` tokens
    dentro de `text` contenga al menos una palabra clave de `keywords`.

    Parámetros:
    - text: texto sobre el que se evalúa (p. ej. "title + abstract").
    - keywords: lista de palabras clave (en cualquier formato); se normalizan.
    - trials: número de simulaciones (cuanto mayor, más estable la estimación).
    - sample_size: tamaño de la ventana aleatoria de tokens en cada simulación.
    - seed: semilla para reproducibilidad (opcional).
    - match_fn: función de coincidencia token-keyword (opcional). Si no se
      provee, se usa coincidencia exacta de token.

    Devuelve:
    - Probabilidad estimada en [0, 1].
    """
    tokens = _tokenize(text)
    if not tokens:
        return 0.0
    kws = [_normalize_text(k) for k in (keywords or []) if _normalize_text(k)]
    if not kws:
        return 0.0
    # si sample_size supera el número de tokens, saturar
    m = max(1, min(sample_size, len(tokens)))
    fmatch = match_fn or _default_match
    rng = random.Random(seed)

    successes = 0
    for _ in range(max(1, trials)):
        # elige una posición inicial uniforme y toma ventana contigua
        start = rng.randint(0, len(tokens) - m)
        window = tokens[start : start + m]
        # ¿Alguna coincidencia token-keyword dentro de la ventana?
        found = False
        for tok in window:
            for kw in kws:
                if fmatch(tok, kw):
                    found = True
                    break
            if found:
                break
        if found:
            successes += 1
    return successes / max(1, trials)


def estimate_relevance_monte_carlo(
    topic: str,
    title: str,
    abstract: str,
    trials: int = 1000,
    sample_size: int = 8,
    seed: int | None = None,
) -> float:
    """
    Estima relevancia por Monte Carlo usando como palabras clave los tokens del
    `topic`. Es un atajo útil cuando no se tiene un conjunto de tokens
    especializados.

    - Normaliza y tokeniza el `topic` para generar keywords.
    - Aplica Monte Carlo sobre `title + abstract`.
    - Devuelve probabilidad estimada en [0, 1].
    """
    text = f"{title or ''} {abstract or ''}"
    keywords = _tokenize(topic)
    return estimate_keyword_match_probability(
        text=text,
        keywords=keywords,
        trials=trials,
        sample_size=sample_size,
        seed=seed,
    )