# Synapse Mentor (`IAfinal`)

Agente inteligente de investigación académica desarrollado en **Python** que automatiza la búsqueda, evaluación de relevancia y análisis profundo de artículos científicos desde **arXiv**, **OpenAlex** y **Crossref**, con exportación a **CSV**, **Google Sheets** y **Notion**.

> Ver documentación técnica completa en [`informe.md`](./informe.md).

## Capacidades Principales

- **Búsqueda multi-fuente con fallback:** consulta `arXiv` (con traducción ligera del tema a inglés) y cae a `OpenAlex` y `Crossref` cuando es necesario.
- **Scoring & Análisis Dual:**
  - Estimación cuantitativa de relevancia mediante simulación **Monte Carlo** + NLP (`nltk`).
  - Evaluación rápida (`quick_relevance_score`) y síntesis profunda (`deep_analysis`: resumen, contribución, prerrequisitos y recomendaciones) con **Google Gemini**.
- **Persistencia & Interfaces:** servidor web **Flask** (`app.py`), CLI (`main.py`), salida en `outputs.csv`, sincronización Top N hacia **Google Sheets** (`gspread`) y **Notion** (`notion-client`).

## Ejecución Local

```bash
pip install -r requirements.txt
python app.py
```
