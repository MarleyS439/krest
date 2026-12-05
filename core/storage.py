"""
Storage manager for collections and environments.
"""
import os
import json
import shutil
from typing import List, Dict, Any, Tuple
from core.models import CollectionFolder, RequestItem, Environment, KeyValueItem

LEGACY_DATA_DIR = os.path.expanduser("~/.local/share/plasmapi")
DATA_DIR = os.path.expanduser("~/.local/share/krest")
COLLECTIONS_FILE = os.path.join(DATA_DIR, "collections.json")
ENVIRONMENTS_FILE = os.path.join(DATA_DIR, "environments.json")
SESSION_FILE = os.path.join(DATA_DIR, "session.json")

class StorageManager:
    @staticmethod
    def ensure_data_dir():
        if not os.path.exists(DATA_DIR) and os.path.exists(LEGACY_DATA_DIR):
            shutil.copytree(LEGACY_DATA_DIR, DATA_DIR)
        os.makedirs(DATA_DIR, exist_ok=True)

    @classmethod
    def load_collections(cls) -> List[CollectionFolder]:
        cls.ensure_data_dir()
        if not os.path.exists(COLLECTIONS_FILE):
            return cls.create_default_collections()

        try:
            with open(COLLECTIONS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [CollectionFolder.from_dict(item) for item in data]
        except Exception:
            return cls.create_default_collections()

    @classmethod
    def save_collections(cls, collections: List[CollectionFolder]):
        cls.ensure_data_dir()
        data = [c.to_dict() for c in collections]
        with open(COLLECTIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    @classmethod
    def load_environments(cls) -> List[Environment]:
        cls.ensure_data_dir()
        if not os.path.exists(ENVIRONMENTS_FILE):
            return cls.create_default_environments()

        try:
            with open(ENVIRONMENTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [Environment.from_dict(item) for item in data]
        except Exception:
            return cls.create_default_environments()

    @classmethod
    def save_environments(cls, environments: List[Environment]):
        cls.ensure_data_dir()
        data = [e.to_dict() for e in environments]
        with open(ENVIRONMENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    @classmethod
    def load_session(cls) -> Dict[str, Any]:
        cls.ensure_data_dir()
        if not os.path.exists(SESSION_FILE):
            return {}
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    @classmethod
    def save_session(cls, session_data: Dict[str, Any]):
        cls.ensure_data_dir()
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)

    @classmethod
    def create_default_collections(cls) -> List[CollectionFolder]:
        example_folder = CollectionFolder(
            name="Exemplos Rápidos (HTTPBin & JSONPlaceholder)",
            items=[
                RequestItem(
                    name="Obter Usuários (GET)",
                    method="GET",
                    url="{{baseUrl}}/users",
                    params=[
                        KeyValueItem(key="_limit", value="5", enabled=True)
                    ],
                    headers=[
                        KeyValueItem(key="Accept", value="application/json", enabled=True)
                    ]
                ),
                RequestItem(
                    name="Criar Post (POST JSON)",
                    method="POST",
                    url="{{baseUrl}}/posts",
                    headers=[
                        KeyValueItem(key="Content-Type", value="application/json", enabled=True)
                    ],
                    body_type="json",
                    body_content='{\n  "title": "Teste KRest",\n  "body": "Requisição feita via cliente nativo KDE Plasma",\n  "userId": 1\n}'
                ),
                RequestItem(
                    name="Testar Echo / Headers (HTTPBin)",
                    method="GET",
                    url="https://httpbin.org/headers",
                    headers=[
                        KeyValueItem(key="X-Client", value="KRest-KDE", enabled=True)
                    ]
                )
            ]
        )
        cls.save_collections([example_folder])
        return [example_folder]

    @classmethod
    def create_default_environments(cls) -> List[Environment]:
        dev_env = Environment(
            name="Desenvolvimento (Mock)",
            variables=[
                KeyValueItem(key="baseUrl", value="https://jsonplaceholder.typicode.com", enabled=True),
                KeyValueItem(key="token", value="meu_token_secreto_123", enabled=True)
            ]
        )
        prod_env = Environment(
            name="Produção",
            variables=[
                KeyValueItem(key="baseUrl", value="https://api.meuservidor.com", enabled=True)
            ]
        )
        envs = [dev_env, prod_env]
        cls.save_environments(envs)
        return envs
