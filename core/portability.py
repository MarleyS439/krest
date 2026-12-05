"""
Import and export compatibility for Bruno (ZIP / .bru / YAML),
Postman Collection (v2.0 / v2.1), OpenAPI Spec (3.x / Swagger 2.0),
and native KRest JSON.
"""
import io
import json
import os
import re
import uuid
import zipfile
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import yaml

from core.i18n import _
from core.models import CollectionFolder, Environment, KeyValueItem, RequestItem

HTTP_METHODS = {"get", "post", "put", "delete", "patch", "head", "options"}
POSTMAN_SCHEMA_V21 = "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"


@dataclass
class ImportResult:
    collections: List[CollectionFolder] = field(default_factory=list)
    environments: List[Environment] = field(default_factory=list)
    format_label: str = ""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_filename(name: str, fallback: str = "item") -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or fallback


def _dedent_block(text: str) -> str:
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    indents = [len(line) - len(line.lstrip(" \t")) for line in lines if line.strip()]
    min_indent = min(indents) if indents else 0
    return "\n".join(line[min_indent:] if len(line) >= min_indent else line for line in lines)


def _indent_block(text: str, spaces: int = 2) -> str:
    prefix = " " * spaces
    return "\n".join(f"{prefix}{line}" if line else "" for line in text.splitlines())


def _split_url_and_query(raw_url: str) -> Tuple[str, List[KeyValueItem]]:
    """Split query string from raw URL if present, preserving {{vars}}."""
    if "?" not in raw_url:
        return raw_url, []
    base, query_str = raw_url.split("?", 1)
    if "#" in query_str:
        query_part, frag = query_str.split("#", 1)
        base = f"{base}#{frag}"
    else:
        query_part = query_str
    params: List[KeyValueItem] = []
    for pair in query_part.split("&"):
        if not pair:
            continue
        if "=" in pair:
            k, v = pair.split("=", 1)
            params.append(KeyValueItem(
                key=urllib.parse.unquote_plus(k),
                value=urllib.parse.unquote_plus(v),
                enabled=True,
            ))
        else:
            params.append(KeyValueItem(key=urllib.parse.unquote_plus(pair), value="", enabled=True))
    return base, params


def _parse_form_lines(body_content: str) -> List[KeyValueItem]:
    items: List[KeyValueItem] = []
    for line in (body_content or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if "=" in stripped:
            k, v = stripped.split("=", 1)
            items.append(KeyValueItem(key=k.strip(), value=v.strip(), enabled=True))
        else:
            items.append(KeyValueItem(key=stripped, value="", enabled=True))
    return items


# ---------------------------------------------------------------------------
# Bruno .bru parser & serializer
# ---------------------------------------------------------------------------

def _parse_bru_blocks(content: str) -> List[Tuple[str, str]]:
    """Parse top-level `name { ... }` blocks from a .bru file."""
    blocks: List[Tuple[str, str]] = []
    i = 0
    n = len(content)

    while i < n:
        # Skip whitespace and comments
        while i < n and content[i].isspace():
            i += 1
        if i >= n:
            break
        if content[i] == "#":
            nl = content.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue

        brace_pos = content.find("{", i)
        if brace_pos == -1:
            break

        header = content[i:brace_pos].strip()
        # Handle block names with spaces/colons like "params:query" or "body:json"
        header = header.splitlines()[-1].strip() if "\n" in header else header

        depth = 1
        j = brace_pos + 1
        in_str = False
        escape = False
        is_raw_block = header.startswith("body:") and header not in (
            "body:form-urlencoded", "body:multipart-form"
        )

        while j < n and depth > 0:
            ch = content[j]
            if is_raw_block:
                if escape:
                    escape = False
                elif ch == "\\" and in_str:
                    escape = True
                elif ch == '"':
                    in_str = not in_str
                elif not in_str:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
            else:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
            j += 1

        body = content[brace_pos + 1 : j - 1] if depth == 0 else content[brace_pos + 1 :]
        if header:
            blocks.append((header, body))
        i = j

    return blocks


def _parse_bru_kv(block_body: str) -> List[KeyValueItem]:
    items: List[KeyValueItem] = []
    for raw_line in block_body.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        enabled = True
        if line.startswith("~"):
            enabled = False
            line = line[1:].lstrip()
        key, val = line.split(":", 1)
        items.append(KeyValueItem(key=key.strip(), value=val.strip(), enabled=enabled))
    return items


def _kv_to_dict(items: List[KeyValueItem]) -> Dict[str, str]:
    return {it.key: it.value for it in items}


def parse_bru_request(content: str, fallback_name: str = "") -> Tuple[RequestItem, int]:
    """Parse a Bruno .bru request file into (RequestItem, seq)."""
    blocks = _parse_bru_blocks(content)
    req = RequestItem(name=fallback_name or _("Request"))
    seq = 9999
    method_body_hint = "none"
    method_auth_hint = "none"

    for name, body in blocks:
        lname = name.lower()
        if lname == "meta":
            meta = _kv_to_dict(_parse_bru_kv(body))
            if meta.get("name"):
                req.name = meta["name"]
            if meta.get("seq", "").isdigit():
                seq = int(meta["seq"])
        elif lname in HTTP_METHODS:
            req.method = lname.upper()
            info = _kv_to_dict(_parse_bru_kv(body))
            raw_url = info.get("url", "")
            base_url, inline_params = _split_url_and_query(raw_url)
            req.url = base_url
            if inline_params:
                req.params.extend(inline_params)
            method_body_hint = info.get("body", "none").lower()
            method_auth_hint = info.get("auth", "none").lower()
        elif lname in ("params:query", "query"):
            kv = _parse_bru_kv(body)
            # Replace inline query params if explicit params:query block exists
            if kv:
                req.params = kv
        elif lname == "headers":
            req.headers = _parse_bru_kv(body)
        elif lname == "auth:bearer":
            kv = _kv_to_dict(_parse_bru_kv(body))
            req.auth_type = "bearer"
            req.auth_data = {"token": kv.get("token", "")}
        elif lname == "auth:basic":
            kv = _kv_to_dict(_parse_bru_kv(body))
            req.auth_type = "basic"
            req.auth_data = {
                "username": kv.get("username", ""),
                "password": kv.get("password", ""),
            }
        elif lname == "auth:apikey":
            kv = _kv_to_dict(_parse_bru_kv(body))
            placement = kv.get("placement", "header").lower()
            req.auth_type = "apikey"
            req.auth_data = {
                "key": kv.get("key", ""),
                "value": kv.get("value", ""),
                "send_to": "query" if placement == "query" else "header",
            }
        elif lname == "body:json":
            req.body_type = "json"
            req.body_content = _dedent_block(body)
        elif lname in ("body:form-urlencoded", "body:multipart-form"):
            req.body_type = "form"
            kv = _parse_bru_kv(body)
            req.body_content = "\n".join(f"{it.key}={it.value}" for it in kv if it.enabled)
        elif lname in ("body:text", "body:xml", "body:graphql", "body"):
            req.body_type = "raw"
            req.body_content = _dedent_block(body)

    if req.body_type == "none" and method_body_hint == "json" and req.body_content:
        req.body_type = "json"
    if req.auth_type == "none" and method_auth_hint in ("bearer", "basic", "apikey"):
        req.auth_type = method_auth_hint

    return req, seq


def parse_bru_environment(content: str, name: str) -> Environment:
    env = Environment(name=name)
    for block_name, body in _parse_bru_blocks(content):
        if block_name.lower() in ("vars", "vars:secret"):
            env.variables.extend(_parse_bru_kv(body))
    return env


def request_to_bru(req: RequestItem, seq: int = 1) -> str:
    """Serialize a RequestItem into Bruno .bru format."""
    lines: List[str] = []
    lines.append("meta {")
    lines.append(f"  name: {req.name}")
    lines.append("  type: http")
    lines.append(f"  seq: {seq}")
    lines.append("}")
    lines.append("")

    body_map = {
        "none": "none",
        "json": "json",
        "form": "formUrlencoded",
        "raw": "text",
    }
    bru_body = body_map.get(req.body_type, "none")
    bru_auth = req.auth_type if req.auth_type in ("bearer", "basic", "apikey") else "none"
    method = (req.method or "GET").lower()

    lines.append(f"{method} {{")
    lines.append(f"  url: {req.url}")
    lines.append(f"  body: {bru_body}")
    lines.append(f"  auth: {bru_auth}")
    lines.append("}")

    if req.params:
        lines.append("")
        lines.append("params:query {")
        for p in req.params:
            prefix = "" if p.enabled else "~"
            lines.append(f"  {prefix}{p.key}: {p.value}")
        lines.append("}")

    if req.headers:
        lines.append("")
        lines.append("headers {")
        for h in req.headers:
            prefix = "" if h.enabled else "~"
            lines.append(f"  {prefix}{h.key}: {h.value}")
        lines.append("}")

    if bru_auth == "bearer":
        lines.append("")
        lines.append("auth:bearer {")
        lines.append(f"  token: {req.auth_data.get('token', '')}")
        lines.append("}")
    elif bru_auth == "basic":
        lines.append("")
        lines.append("auth:basic {")
        lines.append(f"  username: {req.auth_data.get('username', '')}")
        lines.append(f"  password: {req.auth_data.get('password', '')}")
        lines.append("}")
    elif bru_auth == "apikey":
        placement = "query" if req.auth_data.get("send_to") == "query" else "header"
        lines.append("")
        lines.append("auth:apikey {")
        lines.append(f"  key: {req.auth_data.get('key', '')}")
        lines.append(f"  value: {req.auth_data.get('value', '')}")
        lines.append(f"  placement: {placement}")
        lines.append("}")

    if req.body_type == "json" and req.body_content:
        lines.append("")
        lines.append("body:json {")
        lines.append(_indent_block(req.body_content, 2))
        lines.append("}")
    elif req.body_type == "form" and req.body_content:
        lines.append("")
        lines.append("body:form-urlencoded {")
        for it in _parse_form_lines(req.body_content):
            lines.append(f"  {it.key}: {it.value}")
        lines.append("}")
    elif req.body_type == "raw" and req.body_content:
        lines.append("")
        lines.append("body:text {")
        lines.append(_indent_block(req.body_content, 2))
        lines.append("}")

    return "\n".join(lines) + "\n"


def environment_to_bru(env: Environment) -> str:
    lines = ["vars {"]
    for v in env.variables:
        prefix = "" if v.enabled else "~"
        lines.append(f"  {prefix}{v.key}: {v.value}")
    lines.append("}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Bruno / OpenCollection YAML parser & serializer
# ---------------------------------------------------------------------------

def _parse_opencollection_request(data: Dict[str, Any], fallback_name: str = "") -> Tuple[RequestItem, int]:
    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    http = data.get("http") if isinstance(data.get("http"), dict) else data

    name = info.get("name") or data.get("name") or fallback_name or _("Request")
    seq = int(info.get("seq", data.get("seq", 9999))) if str(info.get("seq", data.get("seq", ""))).isdigit() else 9999

    raw_url = str(http.get("url", ""))
    base_url, inline_params = _split_url_and_query(raw_url)
    req = RequestItem(
        name=str(name),
        method=str(http.get("method", "GET")).upper(),
        url=base_url,
    )

    # Params
    raw_params = http.get("params") or data.get("params") or []
    if isinstance(raw_params, list):
        for p in raw_params:
            if not isinstance(p, dict):
                continue
            ptype = str(p.get("type", "query")).lower()
            if ptype in ("query", ""):
                req.params.append(KeyValueItem(
                    key=str(p.get("name", p.get("key", ""))),
                    value=str(p.get("value", "")),
                    enabled=not bool(p.get("disabled", False)) and bool(p.get("enabled", True)),
                ))
    if not req.params and inline_params:
        req.params = inline_params

    # Headers
    raw_headers = http.get("headers") or data.get("headers") or []
    if isinstance(raw_headers, list):
        for h in raw_headers:
            if isinstance(h, dict):
                req.headers.append(KeyValueItem(
                    key=str(h.get("name", h.get("key", ""))),
                    value=str(h.get("value", "")),
                    enabled=not bool(h.get("disabled", False)) and bool(h.get("enabled", True)),
                ))
    elif isinstance(raw_headers, dict):
        for k, v in raw_headers.items():
            req.headers.append(KeyValueItem(key=str(k), value=str(v), enabled=True))

    # Body
    body_obj = http.get("body") or data.get("body")
    if isinstance(body_obj, dict):
        btype = str(body_obj.get("type", "")).lower()
        bdata = body_obj.get("data", "")
        if btype == "json":
            req.body_type = "json"
            req.body_content = json.dumps(bdata, indent=2, ensure_ascii=False) if isinstance(bdata, (dict, list)) else str(bdata or "")
        elif btype in ("form-urlencoded", "formurlencoded", "multipart-form", "form"):
            req.body_type = "form"
            if isinstance(bdata, list):
                req.body_content = "\n".join(
                    f"{it.get('name', it.get('key', ''))}={it.get('value', '')}"
                    for it in bdata if isinstance(it, dict) and not it.get("disabled", False)
                )
            elif isinstance(bdata, dict):
                req.body_content = "\n".join(f"{k}={v}" for k, v in bdata.items())
            else:
                req.body_content = str(bdata or "")
        elif btype in ("text", "raw", "xml", "graphql"):
            req.body_type = "raw"
            req.body_content = str(bdata or "")
    elif isinstance(body_obj, str) and body_obj:
        req.body_type = "raw"
        req.body_content = body_obj

    # Auth
    auth_obj = http.get("auth") or data.get("auth")
    if isinstance(auth_obj, dict):
        atype = str(auth_obj.get("type", "")).lower()
        if atype == "bearer":
            req.auth_type = "bearer"
            req.auth_data = {"token": str(auth_obj.get("token", ""))}
        elif atype == "basic":
            req.auth_type = "basic"
            req.auth_data = {
                "username": str(auth_obj.get("username", "")),
                "password": str(auth_obj.get("password", "")),
            }
        elif atype == "apikey":
            placement = str(auth_obj.get("placement", auth_obj.get("in", "header"))).lower()
            req.auth_type = "apikey"
            req.auth_data = {
                "key": str(auth_obj.get("key", "")),
                "value": str(auth_obj.get("value", "")),
                "send_to": "query" if placement == "query" else "header",
            }

    return req, seq


def _parse_opencollection_folder(data: Dict[str, Any], fallback_name: str = "") -> CollectionFolder:
    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    folder = CollectionFolder(name=str(info.get("name") or data.get("name") or fallback_name or _("Collection")))
    raw_items = data.get("items") or data.get("requests") or []
    for child in raw_items:
        if not isinstance(child, dict):
            continue
        child_info = child.get("info") if isinstance(child.get("info"), dict) else {}
        ctype = str(child_info.get("type") or child.get("type") or "").lower()
        if ctype == "folder" or ("items" in child and "http" not in child and "url" not in child):
            folder.items.append(_parse_opencollection_folder(child))
        else:
            req, _seq = _parse_opencollection_request(child)
            folder.items.append(req)
    return folder


def _request_to_opencollection_dict(req: RequestItem, seq: int = 1) -> Dict[str, Any]:
    http_dict: Dict[str, Any] = {
        "method": req.method.upper(),
        "url": req.url,
    }
    if req.params:
        http_dict["params"] = [
            {
                "name": p.key,
                "value": p.value,
                "type": "query",
                **({"disabled": True} if not p.enabled else {}),
            }
            for p in req.params
        ]
    if req.headers:
        http_dict["headers"] = [
            {
                "name": h.key,
                "value": h.value,
                **({"disabled": True} if not h.enabled else {}),
            }
            for h in req.headers
        ]
    if req.body_type == "json":
        http_dict["body"] = {"type": "json", "data": req.body_content}
    elif req.body_type == "form":
        http_dict["body"] = {
            "type": "form-urlencoded",
            "data": [
                {"name": it.key, "value": it.value}
                for it in _parse_form_lines(req.body_content)
            ],
        }
    elif req.body_type == "raw":
        http_dict["body"] = {"type": "text", "data": req.body_content}

    if req.auth_type == "bearer":
        http_dict["auth"] = {"type": "bearer", "token": req.auth_data.get("token", "")}
    elif req.auth_type == "basic":
        http_dict["auth"] = {
            "type": "basic",
            "username": req.auth_data.get("username", ""),
            "password": req.auth_data.get("password", ""),
        }
    elif req.auth_type == "apikey":
        http_dict["auth"] = {
            "type": "apikey",
            "key": req.auth_data.get("key", ""),
            "value": req.auth_data.get("value", ""),
            "placement": "query" if req.auth_data.get("send_to") == "query" else "header",
        }

    return {
        "info": {
            "name": req.name,
            "type": "http",
            "seq": seq,
        },
        "http": http_dict,
    }


def _folder_to_opencollection_items(folder: CollectionFolder) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for idx, child in enumerate(folder.items, start=1):
        if isinstance(child, CollectionFolder):
            items.append({
                "info": {"name": child.name, "type": "folder", "seq": idx},
                "items": _folder_to_opencollection_items(child),
            })
        elif isinstance(child, RequestItem):
            items.append(_request_to_opencollection_dict(child, seq=idx))
    return items


def export_bruno_yaml(collections: List[CollectionFolder]) -> str:
    if len(collections) == 1:
        root = collections[0]
        doc = {
            "opencollection": "1.0.0",
            "info": {"name": root.name},
            "items": _folder_to_opencollection_items(root),
        }
    else:
        doc = {
            "opencollection": "1.0.0",
            "info": {"name": _("KRest Collections")},
            "items": [
                {
                    "info": {"name": col.name, "type": "folder", "seq": idx},
                    "items": _folder_to_opencollection_items(col),
                }
                for idx, col in enumerate(collections, start=1)
            ],
        }
    return yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, default_flow_style=False)


# ---------------------------------------------------------------------------
# Bruno ZIP import / export
# ---------------------------------------------------------------------------

def import_bruno_zip(file_path: str) -> ImportResult:
    result = ImportResult(format_label="Bruno ZIP")
    with zipfile.ZipFile(file_path, "r") as zf:
        raw_names = [
            n for n in zf.namelist()
            if not n.endswith("/")
            and "__MACOSX/" not in n
            and "/.git/" not in n
            and not n.startswith(".git/")
            and "/node_modules/" not in n
        ]
        if not raw_names:
            raise ValueError(_("The ZIP file is empty."))

        # Detect single common root directory (e.g., "my-api/bruno.json")
        top_parts = {n.split("/", 1)[0] for n in raw_names if "/" in n}
        has_root_files = any("/" not in n for n in raw_names)
        strip_prefix = ""
        if len(top_parts) == 1 and not has_root_files:
            strip_prefix = next(iter(top_parts)) + "/"

        def rel_path(full_name: str) -> str:
            return full_name[len(strip_prefix):] if strip_prefix and full_name.startswith(strip_prefix) else full_name

        # Determine collection name
        col_name = os.path.splitext(os.path.basename(file_path))[0]
        for full_name in raw_names:
            rp = rel_path(full_name)
            if rp == "bruno.json":
                meta = json.loads(zf.read(full_name).decode("utf-8"))
                col_name = meta.get("name") or col_name
                break
            if rp in ("opencollection.yml", "opencollection.yaml"):
                meta = yaml.safe_load(zf.read(full_name).decode("utf-8")) or {}
                if isinstance(meta.get("info"), dict) and meta["info"].get("name"):
                    col_name = meta["info"]["name"]
                break

        root_folder = CollectionFolder(name=col_name)
        dir_folders: Dict[str, CollectionFolder] = {"": root_folder}
        folder_names: Dict[str, str] = {}

        # First pass: folder metadata
        for full_name in raw_names:
            rp = rel_path(full_name)
            parts = rp.split("/")
            fname = parts[-1].lower()
            dir_key = "/".join(parts[:-1])
            if fname == "folder.bru" and dir_key:
                text = zf.read(full_name).decode("utf-8", errors="replace")
                for bname, bbody in _parse_bru_blocks(text):
                    if bname.lower() == "meta":
                        kv = _kv_to_dict(_parse_bru_kv(bbody))
                        if kv.get("name"):
                            folder_names[dir_key] = kv["name"]
            elif fname in ("folder.yml", "folder.yaml") and dir_key:
                data = yaml.safe_load(zf.read(full_name).decode("utf-8", errors="replace")) or {}
                info = data.get("info") if isinstance(data.get("info"), dict) else {}
                if info.get("name") or data.get("name"):
                    folder_names[dir_key] = str(info.get("name") or data.get("name"))

        def get_or_create_dir(dir_key: str) -> CollectionFolder:
            if dir_key in dir_folders:
                return dir_folders[dir_key]
            parent_key = "/".join(dir_key.split("/")[:-1])
            parent_folder = get_or_create_dir(parent_key)
            display_name = folder_names.get(dir_key) or dir_key.split("/")[-1]
            new_folder = CollectionFolder(name=display_name)
            parent_folder.items.append(new_folder)
            dir_folders[dir_key] = new_folder
            return new_folder

        # Second pass: requests & environments
        # Store (seq, folder, RequestItem) so we can preserve Bruno ordering
        requests_by_folder: Dict[str, List[Tuple[int, RequestItem]]] = {}

        for full_name in sorted(raw_names):
            rp = rel_path(full_name)
            parts = rp.split("/")
            fname = parts[-1]
            lower_fname = fname.lower()
            dir_key = "/".join(parts[:-1])

            # Environments
            if parts[0].lower() == "environments" and len(parts) >= 2:
                env_name = os.path.splitext(fname)[0]
                text = zf.read(full_name).decode("utf-8", errors="replace")
                if lower_fname.endswith(".bru"):
                    result.environments.append(parse_bru_environment(text, env_name))
                elif lower_fname.endswith((".yml", ".yaml")):
                    edata = yaml.safe_load(text) or {}
                    vars_list = edata.get("variables") or edata.get("vars") or []
                    env = Environment(name=str(edata.get("name") or env_name))
                    if isinstance(vars_list, list):
                        for v in vars_list:
                            if isinstance(v, dict):
                                env.variables.append(KeyValueItem(
                                    key=str(v.get("name", v.get("key", ""))),
                                    value=str(v.get("value", "")),
                                    enabled=not bool(v.get("disabled", False)),
                                ))
                    elif isinstance(vars_list, dict):
                        for k, v in vars_list.items():
                            env.variables.append(KeyValueItem(key=str(k), value=str(v), enabled=True))
                    result.environments.append(env)
                continue

            if lower_fname in ("bruno.json", "folder.bru", "collection.bru", "opencollection.yml", "opencollection.yaml", "folder.yml", "folder.yaml"):
                continue

            text = zf.read(full_name).decode("utf-8", errors="replace")
            fallback = os.path.splitext(fname)[0]
            if lower_fname.endswith(".bru"):
                req, seq = parse_bru_request(text, fallback_name=fallback)
                get_or_create_dir(dir_key)
                requests_by_folder.setdefault(dir_key, []).append((seq, req))
            elif lower_fname.endswith((".yml", ".yaml")):
                ydata = yaml.safe_load(text)
                if isinstance(ydata, dict) and ("http" in ydata or "url" in ydata):
                    req, seq = _parse_opencollection_request(ydata, fallback_name=fallback)
                    get_or_create_dir(dir_key)
                    requests_by_folder.setdefault(dir_key, []).append((seq, req))

        for dir_key, seq_reqs in requests_by_folder.items():
            target_folder = dir_folders[dir_key]
            seq_reqs.sort(key=lambda pair: (pair[0], pair[1].name.lower()))
            target_folder.items.extend(req for _seq, req in seq_reqs)

        result.collections.append(root_folder)
    return result


def export_bruno_zip(
    collections: List[CollectionFolder],
    file_path: str,
    environments: Optional[List[Environment]] = None,
):
    """Export one or more collections (and optional environments) to a Bruno-compatible ZIP."""
    def write_folder(zf: zipfile.ZipFile, folder: CollectionFolder, prefix: str, is_root: bool):
        if is_root:
            bruno_meta = {
                "version": "1",
                "name": folder.name,
                "type": "collection",
                "ignore": ["node_modules", ".git"],
            }
            zf.writestr(
                f"{prefix}bruno.json",
                json.dumps(bruno_meta, indent=2, ensure_ascii=False),
            )
        else:
            zf.writestr(f"{prefix}folder.bru", f"meta {{\n  name: {folder.name}\n}}\n")

        used_names: Dict[str, int] = {}
        seq = 1
        for child in folder.items:
            if isinstance(child, CollectionFolder):
                sub_name = _safe_filename(child.name, "pasta")
                count = used_names.get(sub_name, 0)
                used_names[sub_name] = count + 1
                if count:
                    sub_name = f"{sub_name}_{count}"
                write_folder(zf, child, f"{prefix}{sub_name}/", is_root=False)
            elif isinstance(child, RequestItem):
                req_name = _safe_filename(child.name, f"request_{seq}")
                count = used_names.get(req_name, 0)
                used_names[req_name] = count + 1
                if count:
                    req_name = f"{req_name}_{count}"
                zf.writestr(f"{prefix}{req_name}.bru", request_to_bru(child, seq=seq))
                seq += 1

    with zipfile.ZipFile(file_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        multi = len(collections) > 1
        used_cols: Dict[str, int] = {}
        for col in collections:
            if multi:
                col_dir = _safe_filename(col.name, "collection")
                count = used_cols.get(col_dir, 0)
                used_cols[col_dir] = count + 1
                if count:
                    col_dir = f"{col_dir}_{count}"
                prefix = f"{col_dir}/"
            else:
                prefix = ""
            write_folder(zf, col, prefix, is_root=True)

        if environments:
            env_prefix = "environments/" if not multi else f"{_safe_filename(collections[0].name, 'collection')}/environments/"
            for env in environments:
                ename = _safe_filename(env.name, "env")
                zf.writestr(f"{env_prefix}{ename}.bru", environment_to_bru(env))


# ---------------------------------------------------------------------------
# Postman Collection v2.0 / v2.1 import & export
# ---------------------------------------------------------------------------

def _postman_auth_value(auth_list_or_dict: Any, key: str) -> str:
    if isinstance(auth_list_or_dict, dict):
        return str(auth_list_or_dict.get(key, ""))
    if isinstance(auth_list_or_dict, list):
        for entry in auth_list_or_dict:
            if isinstance(entry, dict) and entry.get("key") == key:
                return str(entry.get("value", ""))
    return ""


def _parse_postman_url(url_obj: Any) -> Tuple[str, List[KeyValueItem]]:
    if isinstance(url_obj, str):
        return _split_url_and_query(url_obj)
    if not isinstance(url_obj, dict):
        return "", []

    raw = str(url_obj.get("raw", ""))
    base_url, inline_params = _split_url_and_query(raw)
    if not base_url:
        protocol = url_obj.get("protocol", "")
        host = url_obj.get("host", [])
        path = url_obj.get("path", [])
        host_str = ".".join(host) if isinstance(host, list) else str(host)
        path_str = "/".join(path) if isinstance(path, list) else str(path)
        if protocol and host_str:
            base_url = f"{protocol}://{host_str}/{path_str}".rstrip("/")
        elif host_str:
            base_url = f"{host_str}/{path_str}".rstrip("/")

    params: List[KeyValueItem] = []
    if isinstance(url_obj.get("query"), list):
        for q in url_obj["query"]:
            if isinstance(q, dict):
                params.append(KeyValueItem(
                    key=str(q.get("key", "")),
                    value=str(q.get("value", "") or ""),
                    enabled=not bool(q.get("disabled", False)),
                ))
    else:
        params = inline_params
    return base_url, params


def _parse_postman_item(item_data: Dict[str, Any]) -> Any:
    if "item" in item_data and isinstance(item_data["item"], list):
        folder = CollectionFolder(name=str(item_data.get("name") or _("Folder")))
        for child in item_data["item"]:
            if isinstance(child, dict):
                folder.items.append(_parse_postman_item(child))
        return folder

    req_data = item_data.get("request")
    if isinstance(req_data, str):
        return RequestItem(name=str(item_data.get("name") or _("Request")), method="GET", url=req_data)
    if not isinstance(req_data, dict):
        req_data = {}

    base_url, params = _parse_postman_url(req_data.get("url", ""))
    headers: List[KeyValueItem] = []
    for h in req_data.get("header") or []:
        if isinstance(h, dict):
            headers.append(KeyValueItem(
                key=str(h.get("key", "")),
                value=str(h.get("value", "")),
                enabled=not bool(h.get("disabled", False)),
            ))

    body_type = "none"
    body_content = ""
    body_obj = req_data.get("body")
    if isinstance(body_obj, dict):
        mode = str(body_obj.get("mode", "")).lower()
        if mode == "raw":
            raw_text = str(body_obj.get("raw", ""))
            lang = ""
            opts = body_obj.get("options")
            if isinstance(opts, dict) and isinstance(opts.get("raw"), dict):
                lang = str(opts["raw"].get("language", "")).lower()
            has_json_hdr = any(
                h.key.lower() == "content-type" and "json" in h.value.lower()
                for h in headers
            )
            body_type = "json" if (lang == "json" or has_json_hdr) else "raw"
            body_content = raw_text
        elif mode == "urlencoded":
            body_type = "form"
            entries = body_obj.get("urlencoded") or []
            body_content = "\n".join(
                f"{e.get('key', '')}={e.get('value', '')}"
                for e in entries if isinstance(e, dict) and not e.get("disabled", False)
            )
        elif mode == "formdata":
            body_type = "form"
            entries = body_obj.get("formdata") or []
            body_content = "\n".join(
                f"{e.get('key', '')}={e.get('value', '')}"
                for e in entries if isinstance(e, dict) and e.get("type", "text") == "text" and not e.get("disabled", False)
            )

    auth_type = "none"
    auth_data: Dict[str, str] = {}
    auth_obj = req_data.get("auth")
    if isinstance(auth_obj, dict):
        atype = str(auth_obj.get("type", "")).lower()
        if atype == "bearer":
            auth_type = "bearer"
            auth_data = {"token": _postman_auth_value(auth_obj.get("bearer"), "token")}
        elif atype == "basic":
            auth_type = "basic"
            auth_data = {
                "username": _postman_auth_value(auth_obj.get("basic"), "username"),
                "password": _postman_auth_value(auth_obj.get("basic"), "password"),
            }
        elif atype == "apikey":
            auth_type = "apikey"
            placement = _postman_auth_value(auth_obj.get("apikey"), "in").lower()
            auth_data = {
                "key": _postman_auth_value(auth_obj.get("apikey"), "key"),
                "value": _postman_auth_value(auth_obj.get("apikey"), "value"),
                "send_to": "query" if placement == "query" else "header",
            }

    return RequestItem(
        name=str(item_data.get("name") or _("Request")),
        method=str(req_data.get("method", "GET")).upper(),
        url=base_url,
        params=params,
        headers=headers,
        body_type=body_type,
        body_content=body_content,
        auth_type=auth_type,
        auth_data=auth_data,
    )


def import_postman_json(data: Dict[str, Any]) -> ImportResult:
    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    col_name = str(info.get("name") or data.get("name") or _("Postman Collection"))
    folder = CollectionFolder(name=col_name)
    for child in data.get("item") or []:
        if isinstance(child, dict):
            folder.items.append(_parse_postman_item(child))

    result = ImportResult(collections=[folder], format_label="Postman Collection")
    raw_vars = data.get("variable") or []
    if isinstance(raw_vars, list) and raw_vars:
        env = Environment(name=_("{name} (Variables)").format(name=col_name))
        for v in raw_vars:
            if isinstance(v, dict) and v.get("key"):
                env.variables.append(KeyValueItem(
                    key=str(v["key"]),
                    value=str(v.get("value", "")),
                    enabled=not bool(v.get("disabled", False)),
                ))
        if env.variables:
            result.environments.append(env)
    return result


def _request_to_postman_item(req: RequestItem) -> Dict[str, Any]:
    url_obj: Dict[str, Any] = {"raw": req.url}
    if req.params:
        enabled_q = [f"{p.key}={p.value}" for p in req.params if p.enabled and p.key]
        if enabled_q:
            sep = "&" if "?" in req.url else "?"
            url_obj["raw"] = f"{req.url}{sep}{'&'.join(enabled_q)}"
        url_obj["query"] = [
            {
                "key": p.key,
                "value": p.value,
                **({"disabled": True} if not p.enabled else {}),
            }
            for p in req.params
        ]

    pm_req: Dict[str, Any] = {
        "method": req.method.upper(),
        "header": [
            {
                "key": h.key,
                "value": h.value,
                "type": "text",
                **({"disabled": True} if not h.enabled else {}),
            }
            for h in req.headers
        ],
        "url": url_obj,
    }

    if req.body_type == "json":
        pm_req["body"] = {
            "mode": "raw",
            "raw": req.body_content,
            "options": {"raw": {"language": "json"}},
        }
    elif req.body_type == "form":
        pm_req["body"] = {
            "mode": "urlencoded",
            "urlencoded": [
                {"key": it.key, "value": it.value, "type": "text"}
                for it in _parse_form_lines(req.body_content)
            ],
        }
    elif req.body_type == "raw":
        pm_req["body"] = {
            "mode": "raw",
            "raw": req.body_content,
        }

    if req.auth_type == "bearer":
        pm_req["auth"] = {
            "type": "bearer",
            "bearer": [{"key": "token", "value": req.auth_data.get("token", ""), "type": "string"}],
        }
    elif req.auth_type == "basic":
        pm_req["auth"] = {
            "type": "basic",
            "basic": [
                {"key": "username", "value": req.auth_data.get("username", ""), "type": "string"},
                {"key": "password", "value": req.auth_data.get("password", ""), "type": "string"},
            ],
        }
    elif req.auth_type == "apikey":
        pm_req["auth"] = {
            "type": "apikey",
            "apikey": [
                {"key": "key", "value": req.auth_data.get("key", ""), "type": "string"},
                {"key": "value", "value": req.auth_data.get("value", ""), "type": "string"},
                {"key": "in", "value": "query" if req.auth_data.get("send_to") == "query" else "header", "type": "string"},
            ],
        }

    return {"name": req.name, "request": pm_req, "response": []}


def _folder_to_postman_items(folder: CollectionFolder) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for child in folder.items:
        if isinstance(child, CollectionFolder):
            items.append({
                "name": child.name,
                "item": _folder_to_postman_items(child),
            })
        elif isinstance(child, RequestItem):
            items.append(_request_to_postman_item(child))
    return items


def export_postman_json(collections: List[CollectionFolder]) -> str:
    if len(collections) == 1:
        col_name = collections[0].name
        items = _folder_to_postman_items(collections[0])
    else:
        col_name = _("KRest Collections")
        items = [
            {"name": col.name, "item": _folder_to_postman_items(col)}
            for col in collections
        ]

    doc = {
        "info": {
            "_postman_id": str(uuid.uuid4()),
            "name": col_name,
            "schema": POSTMAN_SCHEMA_V21,
        },
        "item": items,
    }
    return json.dumps(doc, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# OpenAPI 3.x / Swagger 2.0 import & export
# ---------------------------------------------------------------------------

def _resolve_ref(spec: Dict[str, Any], obj: Any, seen: Optional[set] = None) -> Any:
    if not isinstance(obj, dict) or "$ref" not in obj:
        return obj
    ref = obj["$ref"]
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return obj
    seen = seen or set()
    if ref in seen:
        return obj
    seen = seen | {ref}
    cur: Any = spec
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return obj
    return _resolve_ref(spec, cur, seen)


def _schema_to_example(spec: Dict[str, Any], schema: Any, depth: int = 0) -> Any:
    if depth > 4:
        return {}
    schema = _resolve_ref(spec, schema)
    if not isinstance(schema, dict):
        return None
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    if "enum" in schema and isinstance(schema["enum"], list) and schema["enum"]:
        return schema["enum"][0]

    for comb in ("allOf", "oneOf", "anyOf"):
        if isinstance(schema.get(comb), list) and schema[comb]:
            if comb == "allOf":
                merged: Dict[str, Any] = {}
                for sub in schema[comb]:
                    ex = _schema_to_example(spec, sub, depth + 1)
                    if isinstance(ex, dict):
                        merged.update(ex)
                return merged
            return _schema_to_example(spec, schema[comb][0], depth + 1)

    stype = schema.get("type")
    if not stype and "properties" in schema:
        stype = "object"
    if stype == "object":
        props = schema.get("properties") or {}
        return {
            k: _schema_to_example(spec, v, depth + 1)
            for k, v in props.items()
        }
    if stype == "array":
        item_ex = _schema_to_example(spec, schema.get("items", {}), depth + 1)
        return [item_ex] if item_ex is not None else []
    if stype == "integer":
        return 0
    if stype == "number":
        return 0.0
    if stype == "boolean":
        return False
    return "string"


def import_openapi(spec: Dict[str, Any]) -> ImportResult:
    info = spec.get("info") if isinstance(spec.get("info"), dict) else {}
    title = str(info.get("title") or "API OpenAPI")
    root_folder = CollectionFolder(name=title)
    tag_folders: Dict[str, CollectionFolder] = {}
    environments: List[Environment] = []

    # Base URL extraction
    base_url = ""
    if isinstance(spec.get("servers"), list) and spec["servers"]:
        srv = spec["servers"][0]
        if isinstance(srv, dict) and srv.get("url"):
            base_url = str(srv["url"]).rstrip("/")
            for vname, vobj in (srv.get("variables") or {}).items():
                if isinstance(vobj, dict) and "default" in vobj:
                    base_url = base_url.replace(f"{{{vname}}}", str(vobj["default"]))
    elif spec.get("host"):
        schemes = spec.get("schemes") or ["https"]
        scheme = schemes[0] if schemes else "https"
        base_path = str(spec.get("basePath") or "").rstrip("/")
        base_url = f"{scheme}://{spec['host']}{base_path}"

    use_base_var = base_url.startswith(("http://", "https://"))
    if use_base_var:
        environments.append(Environment(
            name=f"{title} (Base)",
            variables=[KeyValueItem(key="baseUrl", value=base_url, enabled=True)],
        ))

    security_schemes = (
        (spec.get("components") or {}).get("securitySchemes")
        or spec.get("securityDefinitions")
        or {}
    )
    global_security = spec.get("security") or []

    def resolve_auth(sec_list: Any) -> Tuple[str, Dict[str, str]]:
        if not isinstance(sec_list, list):
            return "none", {}
        for sec_req in sec_list:
            if not isinstance(sec_req, dict):
                continue
            for scheme_name in sec_req.keys():
                scheme = _resolve_ref(spec, security_schemes.get(scheme_name, {}))
                if not isinstance(scheme, dict):
                    continue
                stype = str(scheme.get("type", "")).lower()
                if stype == "http":
                    hscheme = str(scheme.get("scheme", "")).lower()
                    if hscheme == "bearer":
                        return "bearer", {"token": "{{token}}"}
                    if hscheme == "basic":
                        return "basic", {"username": "", "password": ""}
                elif stype == "basic":
                    return "basic", {"username": "", "password": ""}
                elif stype == "apikey":
                    placement = str(scheme.get("in", "header")).lower()
                    return "apikey", {
                        "key": str(scheme.get("name", "X-API-Key")),
                        "value": "{{apiKey}}",
                        "send_to": "query" if placement == "query" else "header",
                    }
        return "none", {}

    paths = spec.get("paths") or {}
    for path_str, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        path_params = path_item.get("parameters") or []
        for method, op in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(op, dict):
                continue

            op_name = str(op.get("summary") or op.get("operationId") or f"{method.upper()} {path_str}")
            url_prefix = "{{baseUrl}}" if use_base_var else base_url
            norm_path = path_str if path_str.startswith("/") else f"/{path_str}"
            full_url = f"{url_prefix}{norm_path}"

            params: List[KeyValueItem] = []
            headers: List[KeyValueItem] = []
            body_type = "none"
            body_content = ""

            all_params = list(path_params) + list(op.get("parameters") or [])
            for p_raw in all_params:
                p = _resolve_ref(spec, p_raw)
                if not isinstance(p, dict):
                    continue
                pin = str(p.get("in", "")).lower()
                pname = str(p.get("name", ""))
                if not pname:
                    continue
                example_val = p.get("example")
                if example_val is None and isinstance(p.get("schema"), dict):
                    ex = _schema_to_example(spec, p["schema"])
                    example_val = ex if not isinstance(ex, (dict, list)) else ""
                val_str = "" if example_val is None else str(example_val)

                if pin == "query":
                    params.append(KeyValueItem(key=pname, value=val_str, enabled=True))
                elif pin == "header":
                    headers.append(KeyValueItem(key=pname, value=val_str, enabled=True))
                elif pin == "body":
                    body_type = "json"
                    ex = _schema_to_example(spec, p.get("schema", {}))
                    body_content = json.dumps(ex, indent=2, ensure_ascii=False)
                elif pin == "formdata":
                    body_type = "form"
                    body_content = f"{body_content}\n{pname}={val_str}".strip()

            # OpenAPI 3 requestBody
            req_body = _resolve_ref(spec, op.get("requestBody"))
            if isinstance(req_body, dict):
                content = req_body.get("content") or {}
                if "application/json" in content:
                    media = content["application/json"] or {}
                    body_type = "json"
                    if "example" in media:
                        ex = media["example"]
                    elif isinstance(media.get("examples"), dict) and media["examples"]:
                        first_ex = next(iter(media["examples"].values()))
                        ex = first_ex.get("value", "") if isinstance(first_ex, dict) else first_ex
                    else:
                        ex = _schema_to_example(spec, media.get("schema", {}))
                    body_content = json.dumps(ex, indent=2, ensure_ascii=False) if isinstance(ex, (dict, list)) else str(ex or "")
                    if not any(h.key.lower() == "content-type" for h in headers):
                        headers.append(KeyValueItem(key="Content-Type", value="application/json", enabled=True))
                elif "application/x-www-form-urlencoded" in content:
                    media = content["application/x-www-form-urlencoded"] or {}
                    body_type = "form"
                    ex = _schema_to_example(spec, media.get("schema", {}))
                    if isinstance(ex, dict):
                        body_content = "\n".join(f"{k}={v}" for k, v in ex.items())
                elif content:
                    first_ct, media = next(iter(content.items()))
                    body_type = "raw"
                    ex = (media or {}).get("example", "")
                    body_content = str(ex)
                    if not any(h.key.lower() == "content-type" for h in headers):
                        headers.append(KeyValueItem(key="Content-Type", value=str(first_ct), enabled=True))

            auth_type, auth_data = resolve_auth(op.get("security") if "security" in op else global_security)
            req = RequestItem(
                name=op_name,
                method=method.upper(),
                url=full_url,
                params=params,
                headers=headers,
                body_type=body_type,
                body_content=body_content,
                auth_type=auth_type,
                auth_data=auth_data,
            )

            tags = op.get("tags") or []
            if tags:
                tag_name = str(tags[0])
                if tag_name not in tag_folders:
                    tag_folders[tag_name] = CollectionFolder(name=tag_name)
                    root_folder.items.append(tag_folders[tag_name])
                tag_folders[tag_name].items.append(req)
            else:
                root_folder.items.append(req)

    return ImportResult(
        collections=[root_folder],
        environments=environments,
        format_label="OpenAPI Spec",
    )


def export_openapi(collections: List[CollectionFolder], as_yaml: bool = True) -> str:
    title = collections[0].name if len(collections) == 1 else _("KRest Collections")
    paths: Dict[str, Dict[str, Any]] = {}
    security_schemes: Dict[str, Any] = {}
    servers_set: List[str] = []

    def walk(folder: CollectionFolder, tag_name: Optional[str]):
        for child in folder.items:
            if isinstance(child, CollectionFolder):
                walk(child, child.name)
            elif isinstance(child, RequestItem):
                raw_url = child.url.strip()
                parsed = urllib.parse.urlsplit(raw_url)
                if parsed.scheme and parsed.netloc:
                    srv = f"{parsed.scheme}://{parsed.netloc}"
                    if srv not in servers_set:
                        servers_set.append(srv)
                    path_key = parsed.path or "/"
                else:
                    # Handle {{baseUrl}}/path
                    m = re.match(r"^\{\{[^}]+\}\}(.*)$", raw_url)
                    path_key = m.group(1) if m else raw_url
                    if not path_key.startswith("/"):
                        path_key = f"/{path_key}"
                    if "?" in path_key:
                        path_key = path_key.split("?", 1)[0]

                op: Dict[str, Any] = {
                    "summary": child.name,
                    "responses": {"200": {"description": "OK"}},
                }
                if tag_name:
                    op["tags"] = [tag_name]

                oa_params: List[Dict[str, Any]] = []
                for p in child.params:
                    if p.key:
                        oa_params.append({
                            "name": p.key,
                            "in": "query",
                            "required": False,
                            "schema": {"type": "string"},
                            "example": p.value,
                        })
                for h in child.headers:
                    if h.key and h.key.lower() != "content-type":
                        oa_params.append({
                            "name": h.key,
                            "in": "header",
                            "required": False,
                            "schema": {"type": "string"},
                            "example": h.value,
                        })
                if oa_params:
                    op["parameters"] = oa_params

                if child.body_type == "json" and child.body_content.strip():
                    try:
                        ex = json.loads(child.body_content)
                    except Exception:
                        ex = child.body_content
                    op["requestBody"] = {
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                                "example": ex,
                            }
                        }
                    }
                elif child.body_type == "form" and child.body_content.strip():
                    props = {it.key: {"type": "string"} for it in _parse_form_lines(child.body_content) if it.key}
                    op["requestBody"] = {
                        "content": {
                            "application/x-www-form-urlencoded": {
                                "schema": {"type": "object", "properties": props}
                            }
                        }
                    }
                elif child.body_type == "raw" and child.body_content:
                    op["requestBody"] = {
                        "content": {
                            "text/plain": {
                                "schema": {"type": "string"},
                                "example": child.body_content,
                            }
                        }
                    }

                if child.auth_type == "bearer":
                    security_schemes["bearerAuth"] = {"type": "http", "scheme": "bearer"}
                    op["security"] = [{"bearerAuth": []}]
                elif child.auth_type == "basic":
                    security_schemes["basicAuth"] = {"type": "http", "scheme": "basic"}
                    op["security"] = [{"basicAuth": []}]
                elif child.auth_type == "apikey":
                    key_name = child.auth_data.get("key") or "X-API-Key"
                    place = "query" if child.auth_data.get("send_to") == "query" else "header"
                    security_schemes["apiKeyAuth"] = {"type": "apiKey", "in": place, "name": key_name}
                    op["security"] = [{"apiKeyAuth": []}]

                paths.setdefault(path_key, {})[child.method.lower()] = op

    for col in collections:
        tag = col.name if len(collections) > 1 else None
        walk(col, tag)

    spec: Dict[str, Any] = {
        "openapi": "3.0.3",
        "info": {"title": title, "version": "1.0.0"},
        "servers": [{"url": s} for s in servers_set] if servers_set else [{"url": "{{baseUrl}}"}],
        "paths": paths,
    }
    if security_schemes:
        spec["components"] = {"securitySchemes": security_schemes}

    if as_yaml:
        return yaml.safe_dump(spec, allow_unicode=True, sort_keys=False, default_flow_style=False)
    return json.dumps(spec, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Unified auto-detecting importer
# ---------------------------------------------------------------------------

def import_from_file(file_path: str) -> ImportResult:
    """Auto-detect format (Bruno ZIP, .bru, Bruno YAML, Postman, OpenAPI, KRest JSON) and import."""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".zip":
        return import_bruno_zip(file_path)

    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()

    if ext == ".bru":
        req, _seq = parse_bru_request(text, fallback_name=os.path.splitext(os.path.basename(file_path))[0])
        folder = CollectionFolder(name=req.name, items=[req])
        return ImportResult(collections=[folder], format_label="Bruno (.bru)")

    if ext in (".yaml", ".yml"):
        data = yaml.safe_load(text)
        return _import_parsed_mapping(data, file_path, is_yaml=True)

    # Default JSON (or unknown text -> try JSON then YAML)
    try:
        data = json.loads(text)
        return _import_parsed_mapping(data, file_path, is_yaml=False)
    except json.JSONDecodeError:
        data = yaml.safe_load(text)
        return _import_parsed_mapping(data, file_path, is_yaml=True)


def _import_parsed_mapping(data: Any, file_path: str, is_yaml: bool) -> ImportResult:
    fallback_name = os.path.splitext(os.path.basename(file_path))[0]

    if isinstance(data, list):
        folders = [CollectionFolder.from_dict(item) for item in data]
        return ImportResult(
            collections=folders,
            format_label="YAML" if is_yaml else "KRest JSON",
        )

    if not isinstance(data, dict):
        raise ValueError(_("Invalid or unsupported file structure."))

    # 1. OpenAPI / Swagger
    if "openapi" in data or "swagger" in data:
        return import_openapi(data)

    # 2. Postman Collection
    info = data.get("info") if isinstance(data.get("info"), dict) else {}
    schema = str(info.get("schema", "")).lower()
    if "getpostman.com" in schema or ("item" in data and isinstance(data["item"], list) and "info" in data):
        return import_postman_json(data)

    # 3. Bruno / OpenCollection YAML
    if "opencollection" in data or ("http" in data and isinstance(data["http"], dict)):
        if "http" in data and "items" not in data:
            req, _seq = _parse_opencollection_request(data, fallback_name=fallback_name)
            return ImportResult(collections=[CollectionFolder(name=req.name, items=[req])], format_label="Bruno YAML")
        folder = _parse_opencollection_folder(data, fallback_name=fallback_name)
        return ImportResult(collections=[folder], format_label="Bruno / OpenCollection YAML")

    # 4. Bruno YAML collection with info + items
    if isinstance(data.get("info"), dict) and isinstance(data.get("items"), list):
        folder = _parse_opencollection_folder(data, fallback_name=fallback_name)
        return ImportResult(collections=[folder], format_label="Bruno YAML")

    # 5. KRest JSON / YAML single folder
    return ImportResult(
        collections=[CollectionFolder.from_dict(data)],
        format_label="YAML" if is_yaml else "KRest JSON",
    )
