# Módulo: llm_gemini — integra IA para filtro rápido y análisis profundo con fallback local
import json
import os
from typing import Tuple, List, Dict

from .models import QuickFilter, Analysis
from .prompts import quick_filter_prompt, deep_analysis_prompt
from . import config
from .arxiv_client import _normalize_query_es_en
from .monte_carlo import estimate_keyword_match_probability

try:
    import google.generativeai as genai
except Exception:
    genai = None

# Configura la librería de IA si hay API key disponible

def _maybe_configure():
    if genai and config.GEMINI_API_KEY and config.USE_GEMINI:
        genai.configure(api_key=config.GEMINI_API_KEY)

# Obtiene el modelo de IA configurado; devuelve None si no está disponible

def _get_model():
    if not genai or not config.GEMINI_API_KEY or not config.USE_GEMINI:
        return None
    return genai.GenerativeModel(config.GEMINI_MODEL)

# Filtro rápido de relevancia: usa IA para obtener score/razón o heurística por keywords

def quick_relevance_score(topic: str, title: str, abstract: str) -> QuickFilter:
    """Devuelve un QuickFilter usando Gemini si está disponible, con fallback local."""
    _maybe_configure()
    model = _get_model()
    prompt = quick_filter_prompt(topic, title, abstract)
    if model:
        try:
            resp = model.generate_content(prompt)
            text = resp.text.strip()
            data = json.loads(text)
            score = float(data.get("relevance_score", 0.0))
            reason = str(data.get("relevance_reason", ""))
            return QuickFilter(relevance_score=score, relevance_reason=reason)
        except Exception as e:
            # Fallback si el modelo no devuelve JSON válido
            pass
    # Fallback simple: coincidencia de palabras clave en título/abstract
    topic_norm = _normalize_query_es_en(topic)
    raw_candidates = [c.strip().lower() for c in topic_norm.split(" OR ") if c.strip()]
    candidates = []
    for rc in raw_candidates:
        if rc.startswith("cat:"):
            continue
        # quita comillas envolventes y espacios
        c = rc.strip('"').strip()
        if c:
            candidates.append(c)
    tl = title.lower()
    al = abstract.lower()
    base_topic = (topic or "").lower()
    # Ampliación: si la intención es 'programacion competitiva' añadimos tokens generales de algoritmos
    must_expand_alg = any(c in ("programacion competitiva", "competitive programming", "programming contests", "coding competitions") for c in candidates)
    # Ampliación: si la intención es 'redes de comunicacion' añadimos tokens de networking/comunicaciones
    network_markers = ("redes de comunicacion", "redes de comunicaciones", "redes inalambricas", "comunicaciones inalambricas",
                       "communication networks", "computer networks", "networking", "wireless networks")
    must_expand_net = (
        any(c in network_markers for c in candidates)
        or any("network" in c for c in candidates)
        or ("redes" in base_topic and "comunic" in base_topic)
    )
    # Ampliación: teoría de la información
    info_markers = ("teoria de la informacion", "teoría de la información", "information theory", "theory of information")
    must_expand_it = (
        any(c in info_markers for c in candidates)
        or ("informacion" in base_topic and "teor" in base_topic)
        or ("information" in base_topic and "theory" in base_topic)
    )
    # Nueva ampliación: historia/Perú y humanidades
    humanities_markers = (
        "historia del peru", "historia de peru", "historia peruana", "peruvian history",
        "inca", "imperio inca", "andean history", "virreinato", "viceroyalty",
        "precolombino", "pre-columbian", "arqueologia", "anthropology", "ethnohistory"
    )
    must_expand_hist = (
        any(c in humanities_markers for c in candidates)
        or ("historia" in base_topic)
        or ("peru" in base_topic)
        or ("inca" in base_topic)
        or ("andino" in base_topic)
        or ("virreinato" in base_topic)
        or ("colonial" in base_topic)
    )
    extra_tokens = set()
    if must_expand_alg:
        extra_tokens.update([
            "algorithm", "algorithms", "data structure", "data structures",
            "graph", "graphs", "dynamic programming", "combinatorial", "optimization",
            "np-hard", "contest", "icpc", "ioi"
        ])
    if must_expand_net:
        extra_tokens.update([
            "network", "networks", "wireless", "routing", "protocol",
            "tcp", "udp", "ip", "sdn", "5g", "lte", "cellular",
            "ad hoc", "mesh", "sensor", "iot", "vehicular", "optical", "satellite",
            "throughput", "latency", "bandwidth", "mac", "link", "transport",
            "congestion control", "bgp"
        ])
    if must_expand_it:
        extra_tokens.update([
            # conceptos base
            "entropy", "mutual information", "information-theoretic", "channel capacity",
            "coding theory", "error correcting", "error-correcting", "rate-distortion",
            "source coding", "channel coding", "compression", "shannon", "fano",
            # términos y códigos frecuentes en títulos/abstracts
            "coding", "code", "codes", "decoder", "encoder", "parity", "syndrome",
            "ldpc", "polar code", "turbo code", "reed-solomon", "bch", "hamming",
            "gilbert-varshamov", "sphere packing", "capacity",
            # resultados y desigualdades clásicas
            "aep", "typical sequences", "data processing inequality",
            "kl divergence", "relative entropy", "renyi entropy", "min-entropy",
            # algoritmos y canales
            "blahut-arimoto", "awgn", "bsc", "bec"
        ])
    if must_expand_hist:
        extra_tokens.update([
            # términos en inglés
            "history", "historical", "peru", "peruvian", "inca", "andean", "viceroyalty",
            "colonial", "pre-columbian", "precolumbian", "archaeology", "anthropology",
            "ethnohistory", "culture", "society", "economy", "political", "cusco",
            # términos en español
            "historia", "peru", "peruano", "inca", "andino", "virreinato", "colonial",
            "precolombino", "arqueologia", "antropologia", "etnohistoria", "cultura",
            "sociedad", "economia", "politico", "cuzco"
        ])
    hay_phrase = any((c in tl) or (c in al) for c in candidates)
    hay_tokens = any((tok in tl) or (tok in al) for tok in extra_tokens)
    hay = hay_phrase or hay_tokens
    score = 0.9 if hay_phrase else (0.72 if hay_tokens else 0.2)
    if hay_phrase:
        reason = "Coincidencia de palabras clave"
    elif hay_tokens and must_expand_net:
        reason = "Coincidencia de tokens de networking/comunicaciones"
    elif hay_tokens and must_expand_alg:
        reason = "Coincidencia de tokens relacionados a algoritmos/contests"
    elif hay_tokens and must_expand_it:
        reason = "Coincidencia de tokens de teoría de la información"
    elif hay_tokens and must_expand_hist:
        reason = "Coincidencia de tokens de historia/humanidades"
    else:
        reason = "Baja coincidencia"
    # Ajuste opcional Monte Carlo: estimación de probabilidad por muestreo
    # - Combina el score heurístico con la probabilidad de coincidencia de keywords.
    if config.USE_MONTE_CARLO:
        text_all = f"{title or ''} {abstract or ''}"
        keywords_mc = list(extra_tokens) or candidates or [tok for tok in (base_topic.split()) if tok]
        try:
            mc_prob = estimate_keyword_match_probability(
                text_all,
                keywords_mc,
                trials=config.MONTE_CARLO_TRIALS,
                sample_size=config.MONTE_CARLO_SAMPLE_SIZE,
            )
            score = max(score, (score + mc_prob) / 2.0)
            reason = reason + " + ajuste Monte Carlo"
        except Exception:
            pass
    return QuickFilter(relevance_score=score, relevance_reason=reason)

# Análisis profundo del paper: resumen, contribución, prerrequisitos y recomendaciones

# Heurística sin tokens: extracción de prerrequisitos y recomendaciones

def _extract_prerequisites(text: str) -> List[str]:
    t = (text or "").lower()
    mapping = [
        ("bayes", "probabilidad"), ("bayesian", "probabilidad"), ("markov", "probabilidad"),
        ("probability", "probabilidad"), ("statistics", "estadística"), ("stochastic", "probabilidad"),
        ("derivative", "cálculo"), ("gradient", "cálculo"), ("integral", "cálculo"),
        ("matrix", "álgebra lineal"), ("eigen", "álgebra lineal"), ("vector", "álgebra lineal"),
        ("optimization", "optimización"), ("convex", "optimización"),
        ("attention", "redes neuronales"), ("transformer", "nlp"), ("embedding", "álgebra lineal"),
        ("convolution", "redes neuronales convolucionales"), ("cnn", "redes neuronales convolucionales"),
        ("reinforcement", "aprendizaje por refuerzo"), ("policy", "aprendizaje por refuerzo"),
        ("graph", "teoría de grafos"), ("entropy", "teoría de la información"),
        ("language model", "modelos de lenguaje"), ("nlp", "nlp"), ("token", "nlp"),
        ("pytorch", "PyTorch"), ("tensorflow", "TensorFlow"), ("python", "programación en Python"),
    ]
    found = set()
    for kw, prereq in mapping:
        if kw in t:
            found.add(prereq)
    if not found:
        found.update(["álgebra lineal", "probabilidad", "programación en Python"])  # base genérica
    return sorted(found)


def _build_recommendations(topic: str) -> Dict[str, List[Dict[str, str]]]:
    tl = (topic or "").lower()
    if any(k in tl for k in ["transformer", "attention", "nlp"]):
        return {
            "principiante": [{
                "title": "The Illustrated Transformer",
                "type": "tutorial",
                "link": "http://jalammar.github.io/illustrated-transformer/",
                "reason": "Explicación visual y accesible del mecanismo de atención/transformers",
            }],
            "intermedio": [{
                "title": "The Annotated Transformer",
                "type": "tutorial",
                "link": "http://nlp.seas.harvard.edu/2018/04/03/attention.html",
                "reason": "Implementación y explicación paso a paso del Transformer",
            }],
            "experto": [{
                "title": "Attention Is All You Need",
                "type": "paper",
                "link": "https://arxiv.org/abs/1706.03762",
                "reason": "Paper fundacional del Transformer para profundizar en detalles técnicos",
            }],
        }
    # Fallback genérico si el tema no es reconocido
    return {
        "principiante": [{
            "title": "Hands-On Machine Learning (Capítulos intro)",
            "type": "textbook",
            "link": "",
            "reason": "Base accesible para iniciarse en ML",
        }],
        "intermedio": [{
            "title": "Deep Learning (Goodfellow) capítulos 6-8",
            "type": "textbook",
            "link": "",
            "reason": "Fundamentos teóricos para avanzar",
        }],
        "experto": [{
            "title": f"ArXiv survey actualizado sobre {topic}",
            "type": "survey",
            "link": "https://arxiv.org/search/?query=" + (topic or "") + "+survey&searchtype=all",
            "reason": "Panorama del estado del arte",
        }],
    }

def deep_analysis(topic: str, level: str, title: str, abstract: str) -> Analysis:
    """Devuelve un Analysis usando Gemini si está disponible, con fallback local."""
    _maybe_configure()
    model = _get_model()
    prompt = deep_analysis_prompt(topic, level, title, abstract)
    if model:
        try:
            resp = model.generate_content(prompt)
            text = resp.text.strip()
            data = json.loads(text)
            return Analysis(
                summary=str(data.get("summary", "")),
                contribution=str(data.get("contribution", "")),
                prerequisites=list(data.get("prerequisites", []) or []),
                recommendations=dict(data.get("recommendations", {}) or {}),
            )
        except Exception:
            pass
    # Fallback heurístico basado en abstract/título
    summary = (abstract or "").strip()
    contribution = f"El estudio aborda el tema '{topic}' y propone enfoques relevantes."
    prerequisites = _extract_prerequisites(f"{title}\n{abstract}")
    recommendations = _build_recommendations(topic)
    return Analysis(
        summary=summary,
        contribution=contribution,
        prerequisites=prerequisites,
        recommendations=recommendations,
    )