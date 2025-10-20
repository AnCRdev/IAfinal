# Módulo: arxiv_client — búsqueda en arXiv y conversión a objetos Paper
import arxiv
from typing import List, Dict
import unicodedata
import re
import json
from textwrap import dedent
from .models import Paper
from . import config

try:
    import google.generativeai as genai
except Exception:
    genai = None

# Nuevas dependencias locales
try:
    from deep_translator import GoogleTranslator
except Exception:
    GoogleTranslator = None

try:
    import nltk
    from nltk.corpus import wordnet as wn
except Exception:
    nltk = None
    wn = None


def _levenshtein(a: str, b: str) -> int:
    a, b = a or "", b or ""
    la, lb = len(a), len(b)
    if la == 0: return lb
    if lb == 0: return la
    dp = list(range(lb + 1))
    for i in range(1, la + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, lb + 1):
            temp = dp[j]
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = temp
    return dp[lb]


def _maybe_configure_ai():
    if genai and config.GEMINI_API_KEY and config.USE_GEMINI:
        genai.configure(api_key=config.GEMINI_API_KEY)

# Funciones de alternativa local (sin IA)

def _translate_es_to_en_local(text: str) -> str:
    t = (text or "").strip()
    if not t or GoogleTranslator is None:
        return ""
    try:
        return GoogleTranslator(source="auto", target="en").translate(t)
    except Exception:
        return ""


def _ensure_wordnet():
    global nltk, wn
    try:
        if wn:
            return wn
        import nltk as _nltk
        from nltk.corpus import wordnet as _wn
        try:
            _wn.synsets("network")
        except LookupError:
            _nltk.download("wordnet", quiet=True)
            _nltk.download("omw-1.4", quiet=True)
        wn = _wn
        nltk = _nltk
        return wn
    except Exception:
        return None


def _expand_synonyms_en_local(terms: List[str]) -> List[str]:
    w = _ensure_wordnet()
    if not w:
        return []
    out = set()
    for term in terms:
        tl = (term or "").strip().lower()
        if not tl:
            continue
        try:
            for syn in w.synsets(tl):
                for lemma in syn.lemmas():
                    name = lemma.name().replace("_", " ").lower()
                    if len(name) >= 3:
                        out.add(name)
        except Exception:
            continue
    return list(out)[:12]


def _categories_from_terms(terms: List[str]) -> List[str]:
    cats = set()
    for t in terms:
        s = (t or "").lower()
        if ("network" in s) or ("communication" in s) or ("wireless" in s):
            cats.add("cs.NI")
        if ("security" in s) or ("cryptograph" in s):
            cats.add("cs.CR")
        if ("information theory" in s) or ("entropy" in s) or ("mutual information" in s) or ("channel capacity" in s) or ("rate distortion" in s) or ("coding theory" in s) or ("error-correcting" in s):
            cats.add("cs.IT")
            cats.add("math.IT")
        if ("signal" in s) or ("audio" in s) or ("speech" in s):
            cats.add("eess.SP")
        if ("vision" in s) or ("image" in s):
            cats.add("cs.CV")
        if "graph" in s:
            cats.add("cs.DS")
    return list(cats)


def _expand_query_ai(cleaned: str) -> Dict[str, List[str]]:
    """Usa IA para expandir la consulta: términos en inglés y categorías arXiv.
    Devuelve {"english_terms": [...], "categories": [...]} o {} si falla.
    """
    _maybe_configure_ai()
    if not genai or not config.USE_GEMINI or not config.GEMINI_API_KEY:
        return {}
    try:
        model = genai.GenerativeModel(config.GEMINI_MODEL)
        prompt = dedent(f"""
        Devuelve solo un JSON con dos claves: english_terms y categories.
        - english_terms: hasta 12 frases en inglés relacionadas al tema para buscar en arXiv.
        - categories: lista de códigos de categorías arXiv relevantes (ej: cs.NI, cs.CR, eess.SP).
        Tema (en español, ya normalizado): "{cleaned}"
        Ejemplo de salida:
        {"english_terms": ["communication networks", "wireless networks"], "categories": ["cs.NI", "cs.CR"]}
        """
        )
        resp = model.generate_content(prompt)
        text = (resp.text or "").strip()
        data = json.loads(text)
        english_terms = list(data.get("english_terms", []) or [])
        categories = list(data.get("categories", []) or [])
        return {"english_terms": english_terms, "categories": categories}
    except Exception:
        return {}


def _clean_intent_es(text: str) -> str:
    """Extrae el tópico de frases naturales y corrige errores comunes en español.
    - Elimina palabras funcionales como "buscame", "quiero", "papers", "de", etc.
    - Corrige tokens con distancia de edición ≤ 2 contra un pequeño vocabulario.
    Devuelve una frase corta en minúsculas y sin acentos.
    """
    t = (text or "").strip().lower()
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode("ascii")
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    stop = {
        "busca", "buscame", "buscar", "buscame", "papers", "paper", "articulos", "articulo",
        "quiero", "por", "favor", "de", "del", "la", "el", "un", "una", "en", "sobre", "acerca",
        "que", "me", "para"
    }
    vocab = {
        "programacion", "competitiva", "aprendizaje", "profundo", "transformadores", "transformador",
        "atencion", "procesamiento", "lenguaje", "natural", "difusion", "redes", "neuronales",
        "vision", "computadora", "grafos", "optimizacion", "probabilidad", "algebra", "lineal",
        "clasificacion", "regresion", "segmentacion", "deteccion", "objetos", "multimodal", "embeddings",
        # añadidos para networking/comunicaciones
        "comunicacion", "comunicaciones", "inalambricas", "inalambrica",
        # añadidos para teoría de la información
        "teoria", "informacion"
    }
    tokens = [tok for tok in t.split() if tok and tok not in stop]
    corrected = []
    for tok in tokens:
        best = tok
        best_d = 3
        for v in vocab:
            d = _levenshtein(tok, v)
            if d < best_d:
                best_d = d
                best = v
                if d == 0:
                    break
        corrected.append(best)
    return " ".join(corrected)


def _normalize_query_es_en(topic: str) -> str:
    """Normaliza consultas en español:
    - Limpia intención en lenguaje natural y corrige errores.
    - Añade equivalentes en inglés para mejorar recall en arXiv.
    - Si hay IA disponible, usa expansión automática (términos y categorías).
    Construye una consulta combinada con OR.
    """
    t = (topic or "").strip()
    if not t:
        return t
    cleaned = _clean_intent_es(t)
    tl = cleaned  # ya está en minúsculas y sin acentos
    # Mapeos de frases españolas → términos ingleses (puede ser múltiple)
    pairs_multi = {
        "programacion competitiva": [
            "competitive programming",
            "programming contests",
            "coding competitions",
            # ampliación hacia temas de algoritmos para mejorar recall en arXiv
            "algorithm design",
            "algorithms",
            "data structures",
            "graph algorithms",
            "dynamic programming",
            "combinatorial optimization",
        ],
        "procesamiento del lenguaje natural": ["natural language processing", "nlp"],
        # nuevos mapeos para redes de comunicación
        "redes de comunicacion": [
            "communication networks",
            "computer networks",
            "networking",
            "wireless networks",
            "network protocols",
            "routing",
            "tcp/ip",
            "sdn",
            "network security",
            "cellular networks",
            "5g",
            "lte",
            "ad hoc networks",
            "sensor networks",
            "iot networks",
            "vehicular networks",
            "optical networks",
            "satellite communications",
            "congestion control",
        ],
        "redes de comunicaciones": [
            "communication networks",
            "computer networks",
            "networking",
            "wireless networks",
            "network protocols",
            "routing",
            "tcp/ip",
            "sdn",
            "network security",
            "cellular networks",
            "5g",
            "lte",
            "ad hoc networks",
            "sensor networks",
            "iot networks",
            "vehicular networks",
            "optical networks",
            "satellite communications",
            "congestion control",
        ],
        "comunicaciones inalambricas": [
            "wireless communications",
            "wireless networks",
            "cellular networks",
            "5g",
            "lte",
            "radio resource management",
        ],
        "redes inalambricas": [
            "wireless networks",
            "wireless communications",
            "mesh networks",
            "ad hoc networks",
            "sensor networks",
        ],
        # teoría de la información (incluye corrección de typos comunes)
        "teoria de la informacion": [
            "information theory",
            "entropy",
            "mutual information",
            "information-theoretic",
            "channel capacity",
            "coding theory",
            "error-correcting codes",
            "rate-distortion",
            "source coding",
            "channel coding",
            "data compression",
            "typical set",
            "kl divergence",
            "renyi entropy",
            "awgn",
            "bsc",
            "bec",
            "polar codes",
            "ldpc",
            "shannon"
        ],
        "teioria de la informacion": [
            "information theory",
            "entropy",
            "mutual information",
            "information-theoretic",
            "channel capacity",
            "coding theory",
            "error-correcting codes",
            "rate-distortion",
            "source coding",
            "channel coding",
            "data compression",
            "typical set",
            "kl divergence",
            "renyi entropy",
            "awgn",
            "bsc",
            "bec",
            "polar codes",
            "ldpc",
            "shannon"
        ],
    }
    # Mapeo de términos simples ya soportados
    pairs_simple = [
        ("nlp", "nlp"),
        ("modelo de lenguaje", "language model"),
        ("modelos de lenguaje", "language models"),
        ("transformadores", "transformers"),
        ("transformador", "transformer"),
        ("atencion", "attention"),
        ("redes neuronales", "neural networks"),
        ("red neuronal", "neural network"),
        ("aprendizaje profundo", "deep learning"),
        ("aprendizaje por refuerzo", "reinforcement learning"),
        ("vision por computadora", "computer vision"),
        ("grafos neuronales", "graph neural networks"),
        ("redes neuronales graficas", "graph neural networks"),
        ("grafos", "graphs"),
        ("modelos de difusion", "diffusion models"),
        ("difusion", "diffusion"),
        ("clasificacion", "classification"),
        ("regresion", "regression"),
        ("segmentacion", "segmentation"),
        ("deteccion de objetos", "object detection"),
        ("percepcion multimodal", "multimodal"),
        ("embeddings", "embeddings"),
        ("probabilidad", "probability"),
        ("algebra lineal", "linear algebra"),
        ("optimizacion", "optimization"),
        # añadidos para networking/comunicaciones
        ("redes", "networks"),
        ("comunicacion", "communication"),
        ("comunicaciones", "communications"),
        ("inalambricas", "wireless"),
        ("redes inalambricas", "wireless networks"),
    ]
    english_terms: List[str] = []
    categories_terms: List[str] = []
    # Expansión automática con IA (si está disponible)
    ai_expansion = _expand_query_ai(tl)
    if ai_expansion:
        english_terms.extend(ai_expansion.get("english_terms", []))
        categories_terms.extend(ai_expansion.get("categories", []) or [])
    # Expansión local (traducción + sinónimos) si IA no está disponible o no devolvió nada
    def _domain_expansion_local(en_core: str) -> List[str]:
        s = (en_core or "").strip().lower()
        ex = []
        if not s:
            return ex
        # Information Theory domain
        if "information theory" in s or "theory of information" in s or "teoria de la informacion" in s:
            ex.extend([
                "information theory",
                "information-theoretic",
                "mutual information",
                "entropy",
                "shannon",
                "fano",
                "channel capacity",
                "coding theory",
                "error-correcting codes",
                "rate-distortion",
                "source coding",
                "channel coding",
                "data compression",
                "typical set",
            ])
        return ex
    if not ai_expansion:
        en_core = _translate_es_to_en_local(tl)
        if en_core:
            english_terms.append(en_core)
            # Dominio: Information Theory
            english_terms.extend(_domain_expansion_local(en_core))
            syns = _expand_synonyms_en_local([en_core])
            english_terms.extend(syns)
            cats2 = _categories_from_terms([en_core] + syns + _domain_expansion_local(en_core))
            categories_terms.extend(cats2)
    # Frases completas
    for es_phrase, en_list in pairs_multi.items():
        # Coincidencia exacta o casi exacta (distancia ≤ 2)
        if es_phrase in tl or _levenshtein(tl, es_phrase) <= 2:
            english_terms.extend(en_list)
            # si la frase es teoría de la información, aplicar categorías
            if "teoria de la informacion" in es_phrase:
                categories_terms.extend(["cs.IT", "math.IT"])
    # Términos simples
    for es, en in pairs_simple:
        if es in tl:
            english_terms.append(en)
    # Normalización y deduplicación
    def _quote_if_phrase(x: str) -> str:
        s = (x or "").strip()
        if not s:
            return ""
        return f'"{s}"' if (" " in s and not s.startswith("cat:")) else s
    en_unique = []
    for i, ft in enumerate(english_terms):
        if ft and ft not in en_unique:
            en_unique.append(ft)
    en_unique = en_unique[:12]
    cat_unique = []
    for c in categories_terms:
        if c and c not in cat_unique:
            cat_unique.append(c)
    # Construye la consulta: (términos) AND (categorías)
    term_group = " OR ".join([_quote_if_phrase(t) for t in en_unique])
    cat_group = " OR ".join([f"cat:{c}" for c in cat_unique])
    if cat_group:
        return f"({term_group}) AND ({cat_group})"
    else:
        return term_group


# Función principal: busca en arXiv por 'topic' y devuelve lista de Paper recientes

def search_papers(topic: str, max_results: int = 15) -> List[Paper]:
    # Permite consultas en español mediante una traducción heurística a inglés
    query = _normalize_query_es_en(topic)
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )
    papers: List[Paper] = []
    for result in search.results():
        papers.append(
            Paper(
                id=result.entry_id,
                title=result.title,
                summary=result.summary,
                authors=[a.name for a in result.authors],
                url=result.pdf_url or result.entry_id,
                published=str(result.published),
            )
        )
    return papers