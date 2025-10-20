import os
import csv
import json
from flask import Flask, render_template, request, redirect, url_for, flash, session
from synapse_mentor.pipeline import run_pipeline
from synapse_mentor import config
from synapse_mentor.notion_client import NotionWriter
from synapse_mentor.sheets_client import OutputWriter

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "synapse-mentor-secret")


def read_outputs(limit: int = 20):
    path = config.CSV_OUTPUT_PATH
    rows = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                rows.append(row)
    rows = rows[-limit:]
    # transformar prerequisites y recommendations_json
    for r in rows:
        r["prerequisites_list"] = [p.strip() for p in (r.get("prerequisites") or "").split(";") if p.strip()]
        try:
            r["recommendations"] = json.loads(r.get("recommendations_json") or "{}")
        except Exception:
            r["recommendations"] = {}
    return rows


def csv_count(path: str) -> int:
    if not os.path.exists(path):
        return 0
    try:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            # salta encabezado
            headers = next(reader, None)
            return sum(1 for _ in reader)
    except Exception:
        return 0


def get_system_status():
    # Notion
    notion_status = {"enabled": False, "database_id": None, "count": 0}
    try:
        notion = NotionWriter()
        notion_status = notion.status()
    except Exception:
        pass
    # Google Sheets
    sheets_status = {"enabled": False, "spreadsheet_id": config.GOOGLE_SHEETS_SPREADSHEET_ID}
    try:
        writer = OutputWriter()
        sheets_status["enabled"] = bool(writer.use_sheets and writer.sheet is not None)
    except Exception:
        pass
    # CSV
    csv_status = {
        "path": config.CSV_OUTPUT_PATH,
        "exists": os.path.exists(config.CSV_OUTPUT_PATH),
        "count": csv_count(config.CSV_OUTPUT_PATH),
    }
    # IA (Gemini)
    gemini_status = {
        "enabled": bool(config.USE_GEMINI and config.GEMINI_API_KEY),
        "available": bool(config.GEMINI_API_KEY),
        "model": config.GEMINI_MODEL if (config.USE_GEMINI and config.GEMINI_API_KEY) else None,
    }
    return {
        "notion": notion_status,
        "sheets": sheets_status,
        "csv": csv_status,
        "gemini": gemini_status,
    }


@app.route("/", methods=["GET"])
def index():
    all_rows = read_outputs(limit=config.MAX_RESULTS or 20)
    try:
        all_rows = sorted(all_rows, key=lambda r: float(r.get("score", 0) or 0.0), reverse=True)
    except Exception:
        pass

    show_history = bool((request.args.get("show_history") or "").lower() in ("1", "true", "yes", "on"))
    show_others = bool((request.args.get("show_others") or "").lower() in ("1", "true", "yes", "on"))

    last_topic = (session.get("last_topic") or "").strip().lower()
    filtered = all_rows
    if not show_history and last_topic:
        filtered = [r for r in all_rows if (r.get("topic") or "").strip().lower() == last_topic]

    top5 = filtered[:5] if filtered else []

    good_others = []
    try:
        for r in filtered[5:]:
            if float(r.get("score", 0) or 0.0) >= config.RELEVANCE_THRESHOLD:
                good_others.append(r)
    except Exception:
        good_others = filtered[5:]

    status = get_system_status()
    defaults = {
        "tema": session.get("last_topic", "transformer"),
        "nivel": session.get("last_level", "principiante"),
        "max": session.get("last_max", config.MAX_RESULTS),
        "use_gemini": bool(session.get("last_use_gemini", config.USE_GEMINI)),
    }
    return render_template(
        "index.html",
        recent=top5,
        others=(good_others if show_others else []),
        others_count=len(good_others),
        ui_show_others=show_others,
        ui_show_history=show_history,
        status=status,
        defaults=defaults,
    )


@app.route("/run", methods=["POST"])
def run():
    tema = request.form.get("tema", "").strip()
    nivel = request.form.get("nivel", "principiante").strip()
    try:
        max_papers = int(request.form.get("max", "")) if request.form.get("max") else None
    except Exception:
        max_papers = None
    if not tema:
        flash("Por favor, ingresa un tema.", "warning")
        return redirect(url_for("index"))
    try:
        config.USE_GEMINI = bool(request.form.get("use_gemini"))
    except Exception:
        config.USE_GEMINI = False

    # Persistir últimos parámetros de búsqueda en sesión
    session["last_topic"] = tema
    session["last_level"] = nivel
    session["last_max"] = max_papers if max_papers is not None else config.MAX_RESULTS
    session["last_use_gemini"] = config.USE_GEMINI

    try:
        registros = run_pipeline(topic=tema, level=nivel, max_results=max_papers)
        if getattr(config, "MONTE_CARLO_ONLY", False):
            modo = "Monte Carlo (solo)"
        elif config.USE_GEMINI:
            modo = "Gemini"
        else:
            modo = "Heurístico"
        flash(f"Pipeline completado ({modo}). Registros generados: {len(registros)}", "success")
    except Exception as e:
        flash(f"Error al ejecutar pipeline: {e}", "danger")
    return redirect(url_for("index"))


if __name__ == "__main__":
    print("Preview: http://localhost:5000/")
    app.run(host="0.0.0.0", port=5000, debug=True)