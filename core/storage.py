"""
Storage manager for collections, environments and session state.

Everything is kept as JSON in the XDG data directory:
$XDG_DATA_HOME/krest (by default ~/.local/share/krest). The folder is created
with mode 0700 and files are written atomically with mode 0600, because
collections and environments may contain tokens and passwords.
"""
import json
import os
import shutil
import tempfile
from typing import Any, Dict, List

from core.i18n import _
from core.models import CollectionFolder, Environment, KeyValueItem, RequestItem

APP_DIR_NAME = "krest"
LEGACY_DIR_NAME = "plasmapi"  # name used by pre-release builds


def xdg_data_home() -> str:
    value = os.environ.get("XDG_DATA_HOME", "").strip()
    # The XDG spec says relative paths must be ignored.
    if value and os.path.isabs(value):
        return value
    return os.path.join(os.path.expanduser("~"), ".local", "share")


def data_dir() -> str:
    return os.path.join(xdg_data_home(), APP_DIR_NAME)


def collections_file() -> str:
    return os.path.join(data_dir(), "collections.json")


def environments_file() -> str:
    return os.path.join(data_dir(), "environments.json")


def session_file() -> str:
    return os.path.join(data_dir(), "session.json")


def _write_json_private(path: str, data: Any) -> None:
    """Write JSON atomically, readable only by the current user."""
    directory = os.path.dirname(path)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class StorageManager:
    @staticmethod
    def ensure_data_dir() -> str:
        target = data_dir()
        legacy = os.path.join(xdg_data_home(), LEGACY_DIR_NAME)
        if not os.path.exists(target) and os.path.isdir(legacy):
            shutil.copytree(legacy, target)
        os.makedirs(target, mode=0o700, exist_ok=True)
        return target

    @classmethod
    def load_collections(cls) -> List[CollectionFolder]:
        cls.ensure_data_dir()
        path = collections_file()
        if not os.path.exists(path):
            return cls.create_default_collections()
        try:
            return [CollectionFolder.from_dict(item) for item in _read_json(path)]
        except Exception:
            return cls.create_default_collections()

    @classmethod
    def save_collections(cls, collections: List[CollectionFolder]):
        cls.ensure_data_dir()
        _write_json_private(collections_file(), [c.to_dict() for c in collections])

    @classmethod
    def load_environments(cls) -> List[Environment]:
        cls.ensure_data_dir()
        path = environments_file()
        if not os.path.exists(path):
            return cls.create_default_environments()
        try:
            return [Environment.from_dict(item) for item in _read_json(path)]
        except Exception:
            return cls.create_default_environments()

    @classmethod
    def save_environments(cls, environments: List[Environment]):
        cls.ensure_data_dir()
        _write_json_private(environments_file(), [e.to_dict() for e in environments])

    @classmethod
    def load_session(cls) -> Dict[str, Any]:
        cls.ensure_data_dir()
        path = session_file()
        if not os.path.exists(path):
            return {}
        try:
            data = _read_json(path)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @classmethod
    def save_session(cls, session_data: Dict[str, Any]):
        cls.ensure_data_dir()
        _write_json_private(session_file(), session_data)

    @classmethod
    def create_default_collections(cls) -> List[CollectionFolder]:
        example_folder = CollectionFolder(
            name=_("Quick Examples (HTTPBin & JSONPlaceholder)"),
            items=[
                RequestItem(
                    name=_("Get Users (GET)"),
                    method="GET",
                    url="{{baseUrl}}/users",
                    params=[KeyValueItem(key="_limit", value="5", enabled=True)],
                    headers=[KeyValueItem(key="Accept", value="application/json", enabled=True)],
                ),
                RequestItem(
                    name=_("Create Post (POST JSON)"),
                    method="POST",
                    url="{{baseUrl}}/posts",
                    headers=[KeyValueItem(key="Content-Type", value="application/json", enabled=True)],
                    body_type="json",
                    body_content='{\n  "title": "KRest test",\n  "body": "Sent from a native KDE Plasma client",\n  "userId": 1\n}',
                ),
                RequestItem(
                    name=_("Echo Headers (HTTPBin)"),
                    method="GET",
                    url="https://httpbin.org/headers",
                    headers=[
                        KeyValueItem(key="X-Client", value="KRest", enabled=True),
                        KeyValueItem(key="Authorization", value="Bearer {{token}}", enabled=False),
                    ],
                ),
            ],
        )
        cls.save_collections([example_folder])
        return [example_folder]

    @classmethod
    def create_default_environments(cls) -> List[Environment]:
        dev_env = Environment(
            name=_("Development (mock)"),
            variables=[
                KeyValueItem(key="baseUrl", value="https://jsonplaceholder.typicode.com", enabled=True),
                KeyValueItem(key="token", value="replace-with-your-token", enabled=True),
            ],
        )
        prod_env = Environment(
            name=_("Production"),
            variables=[
                KeyValueItem(key="baseUrl", value="https://api.example.com", enabled=True),
            ],
        )
        envs = [dev_env, prod_env]
        cls.save_environments(envs)
        return envs
