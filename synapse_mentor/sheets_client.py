# Módulo: sheets_client — escribe registros en Google Sheets o CSV de respaldo
import csv
import os
from typing import List, Dict, Any

from . import config

try:
    import gspread
    from google.oauth2.service_account import Credentials
except Exception:
    gspread = None
    Credentials = None


# Adaptador de salida: intenta Sheets y cae a CSV si no hay configuración
class OutputWriter:
    def __init__(self):
        self.use_sheets = False
        self.sheet = None
        # Intento Google Sheets si hay credenciales e ID
        if (
            gspread
            and Credentials
            and config.GOOGLE_SHEETS_CREDENTIALS_JSON
            and os.path.exists(config.GOOGLE_SHEETS_CREDENTIALS_JSON)
            and config.GOOGLE_SHEETS_SPREADSHEET_ID
        ):
            try:
                scopes = [
                    "https://www.googleapis.com/auth/spreadsheets",
                    "https://www.googleapis.com/auth/drive",
                ]
                creds = Credentials.from_service_account_file(
                    config.GOOGLE_SHEETS_CREDENTIALS_JSON, scopes=scopes
                )
                client = gspread.authorize(creds)
                self.sheet = client.open_by_key(config.GOOGLE_SHEETS_SPREADSHEET_ID).sheet1
                self.use_sheets = True
                # encabezados
                headers = [
                    "topic",
                    "level",
                    "paper_title",
                    "paper_url",
                    "score",
                    "reason",
                    "summary",
                    "contribution",
                    "prerequisites",
                    "recommendations_json",
                ]
                if not self.sheet.get_all_values():
                    self.sheet.append_row(headers)
            except Exception:
                self.use_sheets = False
                self.sheet = None

    # Escribe múltiples registros; ahora SIEMPRE actualiza CSV y, si está disponible, también Sheets
    def write_records(self, rows: List[Dict[str, Any]], sheets_top_n: int | None = None):
        # 1) Google Sheets (opcional)
        if self.use_sheets and self.sheet is not None:
            try:
                rows_for_sheets = rows
                if isinstance(sheets_top_n, int) and sheets_top_n > 0:
                    try:
                        rows_for_sheets = sorted(rows, key=lambda r: r.get("score", 0), reverse=True)[:sheets_top_n]
                    except Exception:
                        rows_for_sheets = rows[:sheets_top_n]
                values = []
                for r in rows_for_sheets:
                    values.append([
                        r["topic"],
                        r["level"],
                        r["paper_title"],
                        r["paper_url"],
                        r["score"],
                        r["reason"],
                        r["summary"],
                        r["contribution"],
                        "; ".join(r["prerequisites"]),
                        r["recommendations_json"],
                    ])
                self.sheet.append_rows(values)
            except Exception:
                # si falla Sheets, continuamos con CSV
                pass

        # 2) CSV (siempre)
        file_exists = os.path.exists(config.CSV_OUTPUT_PATH)
        with open(config.CSV_OUTPUT_PATH, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow([
                    "topic",
                    "level",
                    "paper_title",
                    "paper_url",
                    "score",
                    "reason",
                    "summary",
                    "contribution",
                    "prerequisites",
                    "recommendations_json",
                ])
            for r in rows:
                writer.writerow([
                    r["topic"],
                    r["level"],
                    r["paper_title"],
                    r["paper_url"],
                    r["score"],
                    r["reason"],
                    r["summary"],
                    r["contribution"],
                    "; ".join(r["prerequisites"]),
                    r["recommendations_json"],
                ])