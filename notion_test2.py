import os
from dotenv import load_dotenv
from notion_client import Client

load_dotenv(dotenv_path="d:\\MAYENCA\\333\\.env")

token = os.environ.get("NOTION_API_KEY")
client = Client(auth=token)

db_id = "292e0a59-03c4-8138-88bf-fe770efebf66"
print("Token prefix:", (token or "")[:7])
print("DB ID:", db_id)

props = {
    "Name": {"title": [{"type": "text", "text": {"content": "Prueba pipeline DB"}}]},
    "Level": {"select": {"name": "principiante"}},
    "URL": {"url": "https://example.com/test"},
}

try:
    resp = client.pages.create(parent={"database_id": db_id}, properties=props)
    print("Inserted page id:", resp.get("id"))
except Exception as e:
    print("Error:", e)