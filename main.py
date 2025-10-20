# CLI: punto de entrada del proyecto. Define argumentos y dispara el pipeline
import argparse
from synapse_mentor.pipeline import run_pipeline
from synapse_mentor.notion_client import NotionWriter


def main():
    parser = argparse.ArgumentParser(description="Synapse Mentor - Python + Gemini")
    # --tema: consulta para arXiv; puede ser amplio o específico
    parser.add_argument("--tema", required=True, help="Tema de investigación (consulta para arXiv)")
    # --nivel: orienta el tono y recomendaciones en el análisis
    parser.add_argument("--nivel", required=True, choices=["principiante", "intermedio", "experto"], help="Nivel del usuario")
    # --max: límite superior de papers a considerar en la búsqueda inicial
    parser.add_argument("--max", type=int, default=None, help="Máximo de papers a revisar (default: 15)")
    # --check-notion: imprime estado de Notion antes y después del run
    parser.add_argument("--check-notion", action="store_true", help="Verificar Notion: muestra database_id y páginas antes/después del run")
    args = parser.parse_args()

    pre_notion = None
    if args.check_notion:
        nw = NotionWriter()
        pre_notion = nw.status()
        if not pre_notion.get("enabled"):
            print("Notion no está configurado o accesible.")

    registros = run_pipeline(topic=args.tema, level=args.nivel, max_results=args.max)
    print(f"Se generaron {len(registros)} registros.")
    if not registros:
        print("No hubo coincidencias relevantes según el umbral de relevancia.")
    else:
        print("Los resultados se escribieron en Google Sheets o CSV (según configuración).")

    if args.check_notion:
        nw2 = NotionWriter()
        post_notion = nw2.status()
        if post_notion.get("enabled"):
            pre_count = (pre_notion or {}).get("count", 0)
            post_count = post_notion.get("count", 0)
            delta = post_count - pre_count
            print(f"Notion DB: {post_notion.get('database_id')} | Páginas antes: {pre_count} | Después: {post_count} | Insertadas: {delta}")
        else:
            print("Notion no está configurado o accesible.")


if __name__ == "__main__":
    main()