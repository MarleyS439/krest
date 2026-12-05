"""
Asynchronous HTTP Engine for KRest using QThread.
"""
import time
import json
import urllib.parse
from typing import Optional
from PyQt6.QtCore import QThread, pyqtSignal
import requests
from requests.auth import HTTPBasicAuth

from core.models import RequestItem, ResponseData
from core.env_engine import EnvironmentEngine
from core.i18n import _

class HttpWorker(QThread):
    finished = pyqtSignal(ResponseData)
    error = pyqtSignal(str)

    def __init__(self, request_item: RequestItem, env_engine: EnvironmentEngine, timeout: int = 30, verify_ssl: bool = True):
        super().__init__()
        self.request_item = request_item
        self.env_engine = env_engine
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self._is_aborted = False
        self._session: Optional[requests.Session] = None

    def abort(self):
        self._is_aborted = True
        if self._session:
            self._session.close()

    def run(self):
        try:
            # 1. Resolve URL with environment variables
            raw_url = self.env_engine.interpolate(self.request_item.url).strip()
            if not raw_url:
                self.error.emit(_("The URL is empty. Please enter a valid URL."))
                return

            if not raw_url.startswith(("http://", "https://")):
                raw_url = "http://" + raw_url

            # 2. Build Query Params
            params = {}
            for p in self.request_item.params:
                if p.enabled and p.key.strip():
                    k = self.env_engine.interpolate(p.key.strip())
                    v = self.env_engine.interpolate(p.value)
                    params[k] = v

            # 3. Build Headers
            headers = {}
            for h in self.request_item.headers:
                if h.enabled and h.key.strip():
                    k = self.env_engine.interpolate(h.key.strip())
                    v = self.env_engine.interpolate(h.value)
                    headers[k] = v

            # 4. Handle Auth
            auth = None
            auth_type = self.request_item.auth_type
            auth_data = self.request_item.auth_data or {}
            
            if auth_type == "bearer":
                token = self.env_engine.interpolate(auth_data.get("token", "")).strip()
                if token:
                    headers["Authorization"] = f"Bearer {token}"
            elif auth_type == "basic":
                user = self.env_engine.interpolate(auth_data.get("username", ""))
                pwd = self.env_engine.interpolate(auth_data.get("password", ""))
                auth = HTTPBasicAuth(user, pwd)
            elif auth_type == "apikey":
                key_name = self.env_engine.interpolate(auth_data.get("key", "")).strip()
                key_val = self.env_engine.interpolate(auth_data.get("value", ""))
                send_to = auth_data.get("send_to", "header")
                if key_name:
                    if send_to == "header":
                        headers[key_name] = key_val
                    else:
                        params[key_name] = key_val

            # 5. Handle Body
            data = None
            json_body = None
            body_type = self.request_item.body_type
            body_content = self.request_item.body_content or ""

            if body_type == "json" and body_content.strip():
                resolved_content = self.env_engine.interpolate(body_content)
                try:
                    json_body = json.loads(resolved_content)
                except Exception:
                    # If invalid JSON, send raw with application/json header
                    data = resolved_content.encode("utf-8")
                    if "Content-Type" not in headers:
                        headers["Content-Type"] = "application/json"
            elif body_type == "form" and body_content.strip():
                # Form URL encoded key=value lines or raw
                resolved_content = self.env_engine.interpolate(body_content)
                parsed_form = {}
                for line in resolved_content.splitlines():
                    if "=" in line:
                        fk, fv = line.split("=", 1)
                        parsed_form[fk.strip()] = fv.strip()
                data = parsed_form if parsed_form else resolved_content
                if "Content-Type" not in headers and not parsed_form:
                    headers["Content-Type"] = "application/x-www-form-urlencoded"
            elif body_type == "raw" and body_content:
                data = self.env_engine.interpolate(body_content).encode("utf-8")

            # 6. Prepare Session & Request
            self._session = requests.Session()
            method = self.request_item.method.upper()

            req = requests.Request(
                method=method,
                url=raw_url,
                params=params,
                headers=headers,
                data=data,
                json=json_body,
                auth=auth
            )
            prepared = self._session.prepare_request(req)

            start_time = time.perf_counter()
            response = self._session.send(
                prepared,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0

            if self._is_aborted:
                return

            # 7. Parse Response
            raw_text = response.text
            is_json = False
            json_parsed = None
            try:
                json_parsed = response.json()
                is_json = True
            except Exception:
                pass

            resp_data = ResponseData(
                status_code=response.status_code,
                reason=response.reason or "",
                elapsed_ms=round(elapsed_ms, 2),
                size_bytes=len(response.content),
                headers=dict(response.headers),
                cookies=response.cookies.get_dict(),
                body_text=raw_text,
                is_json=is_json,
                json_data=json_parsed,
                request_url=response.url,
                request_method=method,
                request_headers=dict(prepared.headers)
            )

            self.finished.emit(resp_data)

        except requests.exceptions.Timeout:
            if not self._is_aborted:
                self.error.emit(_("Timed out after {seconds} s. The server took too long to respond.").format(seconds=self.timeout))
        except requests.exceptions.SSLError as e:
            if not self._is_aborted:
                self.error.emit(_("SSL certificate error: {details}\nIf the server uses a self-signed certificate, you can turn off \"Verify SSL\" in the request options.").format(details=str(e)))
        except requests.exceptions.ConnectionError as e:
            if not self._is_aborted:
                self.error.emit(_("Could not connect to the server.\nDetails: {details}").format(details=str(e)))
        except Exception as e:
            if not self._is_aborted:
                self.error.emit(_("Unexpected error while sending the request: {details}").format(details=str(e)))
        finally:
            if self._session:
                self._session.close()
