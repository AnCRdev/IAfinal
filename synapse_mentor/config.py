# Módulo: config — variables de entorno y parámetros por defecto
import os
from dotenv import load_dotenv

# Carga variables desde .env si existe
load_dotenv()

# Configuración principal
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
USE_GEMINI = os.environ.get("USE_GEMINI", "false").lower() in ("1", "true", "yes", "on")

# Umbral de relevancia para el filtro rápido
RELEVANCE_THRESHOLD = float(os.environ.get("RELEVANCE_THRESHOLD", "0.7"))

# Límite de resultados a revisar
MAX_RESULTS = int(os.environ.get("MAX_RESULTS", "15"))

# Google Sheets
GOOGLE_SHEETS_SPREADSHEET_ID = os.environ.get("GOOGLE_SHEETS_SPREADSHEET_ID")
GOOGLE_SHEETS_CREDENTIALS_JSON = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_JSON")

# Notion
NOTION_API_KEY = os.environ.get("NOTION_API_KEY")
NOTION_DATABASE_ID = os.environ.get("NOTION_DATABASE_ID")
NOTION_PAGE_ID = os.environ.get("NOTION_PAGE_ID")  # para autocrear database

# Mapeo de propiedades de Notion (permite adaptar a un database existente)
NOTION_PROPERTY_MAP = {
    "name": "Name",
    "topic": "Topic",
    "level": "Level",
    "url": "URL",
    "score": "Score",
    "reason": "Reason",
    "summary": "Summary",
    "contribution": "Contribution",
    "prerequisites": "Prerequisites",
    "recommendations_json": "Recommendations JSON",
}

# Fallback CSV
CSV_OUTPUT_PATH = os.environ.get("CSV_OUTPUT_PATH", "outputs.csv")

# Monte Carlo (opcional)
USE_MONTE_CARLO = os.environ.get("USE_MONTE_CARLO", "false").lower() in ("1", "true", "yes", "on")
MONTE_CARLO_TRIALS = int(os.environ.get("MONTE_CARLO_TRIALS", "1000"))
MONTE_CARLO_SAMPLE_SIZE = int(os.environ.get("MONTE_CARLO_SAMPLE_SIZE", "8"))
MONTE_CARLO_ONLY = os.environ.get("MONTE_CARLO_ONLY", "true").lower() in ("1", "true", "yes", "on")

# Cantidad de resultados que se envían a Notion (top N)
TOP_N_NOTION = int(os.environ.get("TOP_N_NOTION", "5"))
# Cantidad de resultados que se envían a Google Sheets (top N)
TOP_N_SHEETS = int(os.environ.get("TOP_N_SHEETS", "5"))