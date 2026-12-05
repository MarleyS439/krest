"""
Data models for KRest.
"""
import uuid
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional

from core.i18n import _

@dataclass
class KeyValueItem:
    key: str = ""
    value: str = ""
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KeyValueItem":
        return cls(
            key=data.get("key", ""),
            value=data.get("value", ""),
            enabled=data.get("enabled", True)
        )

@dataclass
class RequestItem:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = field(default_factory=lambda: _("New Request"))
    method: str = "GET"
    url: str = ""
    params: List[KeyValueItem] = field(default_factory=list)
    headers: List[KeyValueItem] = field(default_factory=list)
    body_type: str = "none"  # "none", "json", "form", "raw"
    body_content: str = ""
    auth_type: str = "none"  # "none", "bearer", "basic", "apikey"
    auth_data: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": "request",
            "name": self.name,
            "method": self.method,
            "url": self.url,
            "params": [p.to_dict() for p in self.params],
            "headers": [h.to_dict() for h in self.headers],
            "body_type": self.body_type,
            "body_content": self.body_content,
            "auth_type": self.auth_type,
            "auth_data": self.auth_data
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RequestItem":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name") or _("New Request"),
            method=data.get("method", "GET"),
            url=data.get("url", ""),
            params=[KeyValueItem.from_dict(p) for p in data.get("params", [])],
            headers=[KeyValueItem.from_dict(h) for h in data.get("headers", [])],
            body_type=data.get("body_type", "none"),
            body_content=data.get("body_content", ""),
            auth_type=data.get("auth_type", "none"),
            auth_data=data.get("auth_data", {})
        )

@dataclass
class CollectionFolder:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = field(default_factory=lambda: _("New Collection"))
    items: List[Any] = field(default_factory=list)  # RequestItem or CollectionFolder

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": "folder",
            "name": self.name,
            "items": [item.to_dict() for item in self.items]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CollectionFolder":
        folder = cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name") or _("New Collection"),
            items=[]
        )
        for item_data in data.get("items", []):
            item_type = item_data.get("type", "request")
            if item_type == "folder":
                folder.items.append(CollectionFolder.from_dict(item_data))
            else:
                folder.items.append(RequestItem.from_dict(item_data))
        return folder

@dataclass
class Environment:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = field(default_factory=lambda: _("Environment"))
    variables: List[KeyValueItem] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "variables": [v.to_dict() for v in self.variables]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Environment":
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name") or _("Environment"),
            variables=[KeyValueItem.from_dict(v) for v in data.get("variables", [])]
        )

@dataclass
class ResponseData:
    status_code: int = 0
    reason: str = ""
    elapsed_ms: float = 0.0
    size_bytes: int = 0
    headers: Dict[str, str] = field(default_factory=dict)
    cookies: Dict[str, str] = field(default_factory=dict)
    body_text: str = ""
    is_json: bool = False
    json_data: Any = None
    error_message: Optional[str] = None
    request_url: str = ""
    request_method: str = ""
    request_headers: Dict[str, str] = field(default_factory=dict)
