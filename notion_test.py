import os
from notion_client import Client
from dotenv import load_dotenv


def main():
    # Load .env explicitly
    load_dotenv(dotenv_path="d:\\MAYENCA\\333\\.env")

    token = os.environ.get("NOTION_API_KEY")
    db_id = os.environ.get("NOTION_DATABASE_ID") or "292e0a59-03c4-81a1-a537-c66ba5a39cca"
    print("Token prefix:", (token or "")[:7])
    print("DB ID:", db_id)

    client = Client(auth=token)

    props = {
        "Name": {"title": [{"type": "text", "text": {"content": "Prueba mínima"}}]},
        "Level": {"select": {"name": "principiante"}},
        "URL": {"url": "https://example.com"},
    }

    try:
        resp = client.pages.create(parent={"database_id": db_id}, properties=props)
        print("Created page id:", resp.get("id"))
    except Exception as e:
        print("Error creating page:", e)


if __name__ == "__main__":
    main()