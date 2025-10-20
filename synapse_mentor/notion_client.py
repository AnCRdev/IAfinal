# Módulo: notion_client — escribe registros en una base de datos de Notion si está configurado
from typing import List, Dict, Any

from . import config

try:
    from notion_client import Client
except Exception:
    Client = None


class NotionWriter:
    """Adaptador para crear páginas en un database de Notion.

    Requiere configurar NOTION_API_KEY y (NOTION_DATABASE_ID o NOTION_PAGE_ID) en el entorno.
    Si no están disponibles o ocurre un error, no hace nada (no bloquea el pipeline).
    """

    def __init__(self):
        self.enabled = False
        self.client = None
        self.database_id = None
        if Client and config.NOTION_API_KEY:
            try:
                self.client = Client(auth=config.NOTION_API_KEY)
                if config.NOTION_DATABASE_ID:
                    self.database_id = config.NOTION_DATABASE_ID
                    self.enabled = True
                elif config.NOTION_PAGE_ID:
                    created = self._create_database(config.NOTION_PAGE_ID)
                    if created:
                        self.database_id = created
                        self.enabled = True
            except Exception:
                self.enabled = False

    def _create_database(self, page_id: str) -> str | None:
        """Crea un database en la página indicada con las propiedades necesarias.
        Devuelve el ID del database creado o None si falla.
        """
        try:
            props = config.NOTION_PROPERTY_MAP
            db = self.client.databases.create(
                parent={"type": "page_id", "page_id": page_id},
                title=[{"type": "text", "text": {"content": "Synapse Mentor Papers"}}],
                properties={
                    props["name"]: {"title": {}},
                    props["topic"]: {"rich_text": {}},
                    props["level"]: {
                        "select": {
                            "options": [
                                {"name": "principiante", "color": "green"},
                                {"name": "intermedio", "color": "yellow"},
                                {"name": "experto", "color": "red"},
                            ]
                        }
                    },
                    props["url"]: {"url": {}},
                    props["score"]: {"number": {}},
                    props["reason"]: {"rich_text": {}},
                    props["summary"]: {"rich_text": {}},
                    props["contribution"]: {"rich_text": {}},
                    props["prerequisites"]: {"multi_select": {}},
                    props["recommendations_json"]: {"rich_text": {}},
                },
            )
            return db.get("id")
        except Exception:
            return None

    def write_records(self, rows: List[Dict[str, Any]]):
        if not self.enabled:
            return
        for r in rows:
            props = self._build_properties(r)
            try:
                self.client.pages.create(
                    parent={"database_id": self.database_id},
                    properties=props,
                )
            except Exception as e:
                print(f"[Notion] Error creando página: {e}")
                continue

    def status(self) -> Dict[str, Any]:
        """Devuelve estado de Notion: habilitado, database_id y número de páginas."""
        if not self.client or not self.enabled or not self.database_id:
            return {"enabled": False, "database_id": None, "count": 0}
        total = 0
        try:
            start_cursor = None
            while True:
                if start_cursor:
                    resp = self.client.databases.query(
                        database_id=self.database_id, start_cursor=start_cursor
                    )
                else:
                    resp = self.client.databases.query(database_id=self.database_id)
                results = resp.get("results", [])
                total += len(results)
                if resp.get("has_more"):
                    start_cursor = resp.get("next_cursor")
                else:
                    break
        except Exception:
            pass
        return {"enabled": True, "database_id": self.database_id, "count": total}

    def _build_properties(self, r: Dict[str, Any]) -> Dict[str, Any]:
        """Convierte un registro del pipeline a propiedades del database Notion.
        Se asume que el database tiene las siguientes propiedades:
        - Name (title)
        - Topic (rich_text)
        - Level (select)
        - URL (url)
        - Score (number)
        - Reason (rich_text)
        - Summary (rich_text)
        - Contribution (rich_text)
        - Prerequisites (multi_select)
        - Recommendations JSON (rich_text)
        """
        # Formateadores auxiliares
        def rt(text: str):
            return [{"type": "text", "text": {"content": text or ""}}]

        def ms(items: List[str]):
            return [{"name": i} for i in (items or [])]

        props = config.NOTION_PROPERTY_MAP
        return {
            props["name"]: {"title": rt(r.get("paper_title", ""))},
            props["topic"]: {"rich_text": rt(r.get("topic", ""))},
            props["level"]: {"select": {"name": r.get("level", "")}},
            props["url"]: {"url": r.get("paper_url", "")},
            props["score"]: {"number": float(r.get("score", 0.0))},
            props["reason"]: {"rich_text": rt(r.get("reason", ""))},
            props["summary"]: {"rich_text": rt(r.get("summary", ""))},
            props["contribution"]: {"rich_text": rt(r.get("contribution", ""))},
            props["prerequisites"]: {"multi_select": ms(r.get("prerequisites", []))},
            props["recommendations_json"]: {"rich_text": rt(r.get("recommendations_json", ""))},
        }