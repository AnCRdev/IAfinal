# Módulo: openalex_client — búsqueda de papers en OpenAlex
# Fallback para temas no cubiertos por arXiv (humanidades, historia, etc.)
from typing import List
import json
from urllib.parse import quote_plus
from urllib.request import urlopen

from .models import Paper

API_BASE = "https://api.openalex.org/works"


def _reconstruct_abstract(inv_idx: dict) -> str:
    """Reconstruye texto desde abstract_inverted_index de OpenAlex.
    inv_idx: {"word": [pos1, pos2, ...], ...}
    """
    if not inv_idx:
        return ""
    try:
        max_pos = 0
        for positions in inv_idx.values():
            if positions:
                max_pos = max(max_pos, max(positions))
        words = [""] * (max_pos + 1)
        for word, positions in inv_idx.items():
            for p in positions:
                if 0 <= p < len(words):
                    words[p] = word
        text = " ".join(w for w in words if w)
        return text
    except Exception:
        return ""


def search_papers_openalex(topic: str, max_results: int = 15) -> List[Paper]:
    """Busca trabajos en OpenAlex por coincidencia de texto libre.
    Devuelve lista de Paper compatible con el pipeline.
    """
    q = (topic or "").strip()
    if not q:
        return []
    per_page = max(1, min(max_results, 25))
    url = f"{API_BASE}?search={quote_plus(q)}&per_page={per_page}"
    try:
        with urlopen(url) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []

    results = data.get("results", []) or []
    papers: List[Paper] = []
    for r in results:
        title = r.get("title") or r.get("display_name") or ""
        inv_idx = r.get("abstract_inverted_index") or {}
        summary = _reconstruct_abstract(inv_idx)
        authors = []
        for a in (r.get("authorships") or []):
            name = (a.get("author") or {}).get("display_name")
            if name:
                authors.append(name)
        # Seleccionar URL preferida
        url_primary = None
        loc = r.get("primary_location") or {}
        url_primary = loc.get("pdf_url") or loc.get("source_url") or loc.get("landing_page_url")
        if not url_primary:
            oa = r.get("open_access") or {}
            url_primary = oa.get("oa_url")
        url_primary = url_primary or (r.get("id") or "")
        published = r.get("publication_date") or str(r.get("publication_year") or "")
        papers.append(Paper(
            id=str(r.get("id") or title),
            title=title,
            summary=summary,
            authors=authors,
            url=url_primary,
            published=published,
        ))
    return papers