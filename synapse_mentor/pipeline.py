# Módulo: pipeline — orquesta búsqueda, filtrado, análisis y persistencia de resultados
import json
from typing import List

from .models import Record, Paper
from .arxiv_client import search_papers
from .llm_gemini import quick_relevance_score, deep_analysis
from .sheets_client import OutputWriter
from .notion_client import NotionWriter
from . import config
from .monte_carlo import estimate_relevance_monte_carlo, estimate_keyword_match_probability

# Punto de entrada del flujo: ejecuta todo el proceso y devuelve registros

def run_pipeline(topic: str, level: str, max_results: int | None = None) -> List[Record]:
    max_results = max_results or config.MAX_RESULTS
    papers: List[Paper] = search_papers(topic, max_results=max_results)

    # Fallback: si arXiv no devuelve nada, intentar OpenAlex para cobertura general
    if not papers:
        try:
            from .openalex_client import search_papers_openalex
            papers = search_papers_openalex(topic, max_results=max_results)
        except Exception:
            papers = []
        # Fallback adicional: intentar Crossref si aún no hay resultados
        if not papers:
            try:
                from .crossref_client import search_papers_crossref
                papers = search_papers_crossref(topic, max_results=max_results)
            except Exception:
                papers = []

    writer = OutputWriter()
    notion = NotionWriter()

    selected: List[Record] = []

    # Normaliza/Traduce el tópico a inglés para coincidencia basada en keywords
    topic_en = topic
    try:
        from deep_translator import GoogleTranslator
        _te = GoogleTranslator(source="auto", target="en").translate(topic or "")
        if _te:
            topic_en = _te
    except Exception:
        pass

    # Modo MC-only: selecciona exclusivamente por Monte Carlo y retorna
    if getattr(config, "MONTE_CARLO_ONLY", False) and papers:
        mc_threshold = max(0.35, config.RELEVANCE_THRESHOLD - 0.4)
        scored: List[tuple[float, Paper]] = []
        for p in papers:
            prob = estimate_relevance_monte_carlo(
                topic_en,
                p.title,
                p.summary,
                trials=getattr(config, "MONTE_CARLO_TRIALS", 1000),
                sample_size=getattr(config, "MONTE_CARLO_SAMPLE_SIZE", 8),
            )
            scored.append((prob, p))
        scored.sort(key=lambda x: x[0], reverse=True)
        for prob, p in scored[:max_results]:
            if prob < mc_threshold:
                continue
            analysis = deep_analysis(topic, level, p.title, p.summary)
            rec = Record(
                topic=topic,
                level=level,
                paper_title=p.title,
                paper_url=p.url,
                score=prob,
                reason=f"Monte Carlo (solo, p={prob:.2f})",
                summary=analysis.summary,
                contribution=analysis.contribution,
                prerequisites=analysis.prerequisites,
                recommendations=analysis.recommendations,
            )
            selected.append(rec)

        # Fallback MC-only: coincidencia por subcadena si no hubo seleccionados
        if not selected:
            def _substring_match(tok: str, kw: str) -> bool:
                return (kw in tok) or (tok in kw)
            scored_sub: List[tuple[float, Paper]] = []
            for p in papers:
                text = f"{p.title or ''} {p.summary or ''}"
                prob_sub = estimate_keyword_match_probability(
                    text=text,
                    keywords=(topic_en or '').split(),
                    trials=getattr(config, "MONTE_CARLO_TRIALS", 1000),
                    sample_size=getattr(config, "MONTE_CARLO_SAMPLE_SIZE", 8),
                    match_fn=_substring_match,
                )
                scored_sub.append((prob_sub, p))
            scored_sub.sort(key=lambda x: x[0], reverse=True)
            mc_threshold_sub = max(0.20, mc_threshold - 0.15)
            for prob, p in scored_sub[:max_results]:
                if prob < mc_threshold_sub:
                    continue
                analysis = deep_analysis(topic, level, p.title, p.summary)
                rec = Record(
                    topic=topic,
                    level=level,
                    paper_title=p.title,
                    paper_url=p.url,
                    score=prob,
                    reason=f"Monte Carlo (solo, subcadena p={prob:.2f})",
                    summary=analysis.summary,
                    contribution=analysis.contribution,
                    prerequisites=analysis.prerequisites,
                    recommendations=analysis.recommendations,
                )
                selected.append(rec)

        # Persistencia y retorno inmediato
        rows = []
        for r in selected:
            rows.append({
                "topic": r.topic,
                "level": r.level,
                "paper_title": r.paper_title,
                "paper_url": r.paper_url,
                "score": r.score,
                "reason": r.reason,
                "summary": r.summary,
                "contribution": r.contribution,
                "prerequisites": r.prerequisites,
                "recommendations_json": json.dumps(r.recommendations, ensure_ascii=False),
            })
        if rows:
            writer.write_records(rows, sheets_top_n=getattr(config, "TOP_N_SHEETS", 5))
            try:
                rows_sorted = sorted(rows, key=lambda r: r.get("score", 0), reverse=True)
                rows_top = rows_sorted[:getattr(config, "TOP_N_NOTION", 5)]
                notion.write_records(rows_top)
            except Exception:
                pass
        return selected

    for p in papers:
        qf = quick_relevance_score(topic, p.title, p.summary)
        if qf.relevance_score < config.RELEVANCE_THRESHOLD:
            continue
        analysis = deep_analysis(topic, level, p.title, p.summary)
        rec = Record(
            topic=topic,
            level=level,
            paper_title=p.title,
            paper_url=p.url,
            score=qf.relevance_score,
            reason=qf.relevance_reason,
            summary=analysis.summary,
            contribution=analysis.contribution,
            prerequisites=analysis.prerequisites,
            recommendations=analysis.recommendations,
        )
        selected.append(rec)

    # Segundo intento con umbral adaptativo si no hubo seleccionados
    if not selected and papers:
        adaptive_threshold = max(0.4, config.RELEVANCE_THRESHOLD - 0.3)
        for p in papers:
            qf = quick_relevance_score(topic, p.title, p.summary)
            if qf.relevance_score < adaptive_threshold:
                continue
            analysis = deep_analysis(topic, level, p.title, p.summary)
            rec = Record(
                topic=topic,
                level=level,
                paper_title=p.title,
                paper_url=p.url,
                score=qf.relevance_score,
                reason=qf.relevance_reason,
                summary=analysis.summary,
                contribution=analysis.contribution,
                prerequisites=analysis.prerequisites,
                recommendations=analysis.recommendations,
            )
            selected.append(rec)

    # Tercer intento: selección por Monte Carlo si está activado y no hay seleccionados
    if not selected and papers and getattr(config, "USE_MONTE_CARLO", False):
        mc_threshold = max(0.35, config.RELEVANCE_THRESHOLD - 0.4)
        scored: List[tuple[float, Paper]] = []
        for p in papers:
            prob = estimate_relevance_monte_carlo(
                topic_en,
                p.title,
                p.summary,
                trials=getattr(config, "MONTE_CARLO_TRIALS", 1000),
                sample_size=getattr(config, "MONTE_CARLO_SAMPLE_SIZE", 8),
            )
            scored.append((prob, p))
        scored.sort(key=lambda x: x[0], reverse=True)
        for prob, p in scored[:max_results]:
            if prob < mc_threshold:
                continue
            analysis = deep_analysis(topic, level, p.title, p.summary)
            rec = Record(
                topic=topic,
                level=level,
                paper_title=p.title,
                paper_url=p.url,
                score=prob,
                reason=f"Monte Carlo (p={prob:.2f})",
                summary=analysis.summary,
                contribution=analysis.contribution,
                prerequisites=analysis.prerequisites,
                recommendations=analysis.recommendations,
            )
            selected.append(rec)

    # Persistencia
    rows = []
    for r in selected:
        rows.append({
            "topic": r.topic,
            "level": r.level,
            "paper_title": r.paper_title,
            "paper_url": r.paper_url,
            "score": r.score,
            "reason": r.reason,
            "summary": r.summary,
            "contribution": r.contribution,
            "prerequisites": r.prerequisites,
            "recommendations_json": json.dumps(r.recommendations, ensure_ascii=False),
        })
    if rows:
        writer.write_records(rows, sheets_top_n=getattr(config, "TOP_N_SHEETS", 5))
        try:
            rows_sorted = sorted(rows, key=lambda r: r.get("score", 0), reverse=True)
            rows_top = rows_sorted[:getattr(config, "TOP_N_NOTION", 5)]
            notion.write_records(rows_top)
        except Exception:
            pass
    return selected