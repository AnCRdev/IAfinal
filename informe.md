# Informe del Proyecto — Synapse Mentor

## 1. Resumen
Synapse Mentor es un agente que automatiza la búsqueda, filtrado y análisis de papers académicos (principalmente desde arXiv) y persiste los resultados en Google Sheets y CSV, con integración opcional a Notion. Ofrece una interfaz web (Flask) y una CLI.

- Entrada: `tema` (consulta), `nivel` (principiante/intermedio/experto), `max` (límite de papers).
- Proceso: búsqueda → filtro rápido → análisis profundo → selección → persistencia.
- Salida: registros con resumen, contribución, prerrequisitos y recomendaciones; guardados en `outputs.csv`, Google Sheets (Top N) y Notion (Top N).

## 2. Arquitectura y Módulos Clave
- `app.py`: servidor Flask, UI y rutas (`/` e `/run`). Lee `outputs.csv`, muestra Top 5 por `score` y estado del sistema.
- `templates/index.html`: vista principal. Formulario de ejecución y tablas de resultados.
- `synapse_mentor/pipeline.py`: orquesta todo el flujo. Expone `run_pipeline(topic, level, max_results)`.
- `synapse_mentor/arxiv_client.py`: búsqueda en arXiv; incluye traducción ligera del tema a inglés.
- `synapse_mentor/openalex_client.py` y `crossref_client.py`: fallbacks si arXiv no devuelve resultados.
- `synapse_mentor/llm_gemini.py`: `quick_relevance_score` (filtro rápido) y `deep_analysis` (análisis profundo con resumen, contribución, prerrequisitos y recomendaciones).
- `synapse_mentor/monte_carlo.py`: estimaciones de relevancia usando simulación Monte Carlo y coincidencia por subcadena.
- `synapse_mentor/notion_client.py`: escribe páginas a Notion; `status()` reporta enabled, `database_id` y conteo.
- `synapse_mentor/sheets_client.py`: escribe filas a Google Sheets (Top N) y siempre a CSV.
- `synapse_mentor/config.py`: configuración central (entorno, umbrales, límites Top N, claves, etc.).
- `synapse_mentor/models.py`: tipos de dato (`Record`, `Paper`).

## 3. Flujo de Procesamiento (Secuencia General)
1. Entrada (UI o CLI): `tema`, `nivel`, `max`.
2. Búsqueda: `arxiv_client.search_papers`. Si no hay resultados, intenta OpenAlex y luego Crossref.
3. Filtro rápido: por cada paper, `llm_gemini.quick_relevance_score`. Se descartan los que estén por debajo de `RELEVANCE_THRESHOLD`.
4. Análisis profundo: para los seleccionados, `llm_gemini.deep_analysis` produce resumen, contribución, prerrequisitos y recomendaciones adaptadas al `nivel`.
5. Selección y Fallbacks:
   - Primer pase: usa el umbral estándar.
   - Segundo pase: si no hay seleccionados, reduce el umbral (adaptativo) y repite.
   - Tercer pase (opcional): si `USE_MONTE_CARLO=true`, usa Monte Carlo para estimar relevancia y seleccionar.
6. Persistencia:
   - Construye `rows` (dicts con campos clave) y:
     - Google Sheets: envía solo el Top N por `score` (`TOP_N_SHEETS`).
     - CSV: guarda todos los registros (sin filtro).
     - Notion: envía solo el Top N por `score` (`TOP_N_NOTION`).
7. Visualización (UI): lee `outputs.csv`, ordena por `score`, muestra Top 5 y otros (si el usuario lo habilita).

## 4. Modo Monte Carlo Only
Este modo salta el filtro rápido y la secuencia general; selecciona exclusivamente vía Monte Carlo.

- Activación: `MONTE_CARLO_ONLY=true` en `.env` o en el entorno.
- Secuencia:
  1. Traduce el `tema` a inglés para mejorar coincidencias (`deep_translator`).
  2. Calcula `prob` de relevancia por paper con `estimate_relevance_monte_carlo` (parámetros: `MONTE_CARLO_TRIALS`, `MONTE_CARLO_SAMPLE_SIZE`).
  3. Ordena por `prob` y aplica umbral `mc_threshold = max(0.35, RELEVANCE_THRESHOLD - 0.4)`. Selecciona los que lo superen.
  4. Realiza `deep_analysis` para cada seleccionado.
  5. Fallback si no hubo seleccionados: coincidencia por subcadena con `estimate_keyword_match_probability`, umbral más bajo.
  6. Persistencia inmediata:
     - Google Sheets: Top N (`TOP_N_SHEETS`) por `score` (igual que en el flujo general).
     - CSV: todos los registros.
     - Notion: Top N (`TOP_N_NOTION`).

> Nota: En MC-only, el campo `reason` en los registros indica claramente el origen: `Monte Carlo (solo, p=...)` o `Monte Carlo (solo, subcadena p=...)`.

## 5. Configuración (Variables Principales)
- Umbrales y límites:
  - `MAX_RESULTS`: número máximo de resultados a considerar.
  - `RELEVANCE_THRESHOLD`: umbral mínimo de `score` en el filtro rápido.
  - `TOP_N_NOTION`: límite de páginas enviadas a Notion.
  - `TOP_N_SHEETS`: límite de filas enviadas a Google Sheets.
- IA (Gemini):
  - `USE_GEMINI`: habilita uso de Gemini.
  - `GEMINI_API_KEY`, `GEMINI_MODEL`.
- Monte Carlo:
  - `USE_MONTE_CARLO`: habilita el tercer pase basado en MC si la secuencia general no seleccionó nada.
  - `MONTE_CARLO_TRIALS`, `MONTE_CARLO_SAMPLE_SIZE`.
  - `MONTE_CARLO_ONLY`: selecciona exclusivamente con MC.
- Persistencia y UI:
  - `GOOGLE_SHEETS_CREDENTIALS_JSON`, `GOOGLE_SHEETS_SPREADSHEET_ID`.
  - `NOTION_TOKEN`, `NOTION_DATABASE_ID`.
  - `CSV_OUTPUT_PATH` (por defecto `outputs.csv`).
  - `FLASK_SECRET` (clave de sesión Flask).

## 6. Campos de los Registros
Cada fila contiene:
- `topic`, `level`, `paper_title`, `paper_url`.
- `score` y `reason` (origen del score o método de selección).
- `summary`, `contribution`, `prerequisites` (lista), `recommendations_json` (dict serializado).

## 7. Ejecución
- CLI:
  - `python D:\MAYENCA\333\main.py --tema "transformer" --nivel intermedio --max 10 --check-notion`
  - Mensaje de salida: cantidad de registros y estado Notion (si `--check-notion`).
- Web (Flask):
  - `python D:\MAYENCA\333\app.py` → abrir `http://localhost:5000/`.
  - Formulario con `tema`, `nivel`, `max` y opción `Usar IA avanzada (Gemini)`.

## 8. Estado del Sistema (UI)
La tarjeta "Estado del Sistema" muestra:
- Notion: habilitado y conteo de páginas (`status.notion.count`).
- Google Sheets: si está activo (credenciales y Spreadsheet válidos).
- CSV: ruta y número de registros.
- IA: si Gemini está habilitado o se usa heurístico.

## 9. Ajustes de "Top N"
- Notion: `TOP_N_NOTION` (por defecto 5).
- Google Sheets: `TOP_N_SHEETS` (por defecto 5).
- UI: muestra un Top 5 en la tabla principal, ordenado por `score`.

## 10. Consideraciones
- Si Sheets no está configurado, el sistema sigue guardando en CSV.
- La UI lee `outputs.csv`, por eso verás todos los registros (aunque Sheets y Notion reciban solo Top N).
- En MC-only, el umbral es más permisivo que el filtro rápido estándar.

## 11. Próximos Pasos Sugeridos
- Selector en la UI para ajustar el Top N sin modificar `.env`.
- Métrica visible para conteo de filas insertadas en Sheets.
- Pruebas automatizadas básicas para `pipeline.py` y `sheets_client.py`.