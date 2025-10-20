# Módulo: crossref_client — búsqueda de papers en Crossref
# Fallback adicional para ampliar cobertura cuando arXiv/OpenAlex no traen resultados
from typing import List
import json
from urllib.parse import quote_plus
from urllib.request import urlopen

from .models import Paper

API_BASE = "https://api.crossref.org/works"


def search_papers_crossref(topic: str, max_results: int = 15) -> List[Paper]:
    """Busca trabajos en Crossref por coincidencia de texto libre.
    Devuelve lista de Paper compatible con el pipeline.
    """
    q = (topic or "").strip()
    if not q:
        return []
    rows = max(1, min(max_results, 25))
    # Crossref usa 'query' y filtra por tipo de contenido si se desea; aquí libre
    url = f"{API_BASE}?query={quote_plus(q)}&rows={rows}"
    try:
        with urlopen(url) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return []

    items = ((data.get("message") or {}).get("items") or [])
    papers: List[Paper] = []
    for it in items:
        title_list = it.get("title") or []
        title = title_list[0] if title_list else (it.get("container-title") or [""])[0]
        # Crossref no siempre trae abstract en abierto
        abstract = it.get("abstract") or ""
        # autores
        authors = []
        for a in (it.get("author") or []):
            name = " ".join([p for p in [a.get("given"), a.get("family")] if p])
            if name:
                authors.append(name)
        # URL preferida
        url_primary = None
        # intenta 'link' (puede incluir PDFs) o 'URL' oficial
        links = it.get("link") or []
        for l in links:
            if l.get("URL") and (l.get("content-type") or "").lower() in ("application/pdf", "text/html"):
                url_primary = l.get("URL")
                break
        if not url_primary:
            url_primary = it.get("URL") or ""
        published = ""
        issued = it.get("issued") or {}
        parts = issued.get("date-parts") or []
        if parts and parts[0]:
            y = parts[0][0]
            published = str(y)
        papers.append(Paper(
            id=str(it.get("DOI") or title),
            title=title or "",
            summary=abstract or "",
            authors=authors,
            url=url_primary or "",
            published=published,
        ))
    return papers