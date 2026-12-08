"""
HTTP client for the GeoMaster C++17 REST backend + Firebase Cloud Sync (REST API).
Uses only Python standard library (urllib, json) — zero external dependencies required.
"""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional


def _make_ssl_context() -> ssl.SSLContext:
    env_ca = os.environ.get("SSL_CERT_FILE")
    if env_ca and os.path.isfile(env_ca):
        return ssl.create_default_context(cafile=env_ca)
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_SSL_CTX = _make_ssl_context()


class GeoMasterApiClient:
    def __init__(self, base_url: str = "http://127.0.0.1:8080", timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, str]] = None,
        raw: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            qs = urllib.parse.urlencode(params)
            url = f"{url}?{qs}"
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            content = resp.read()
            if raw:
                return content
            return json.loads(content.decode("utf-8"))

    def health(self) -> Dict[str, Any]:
        return self._request("GET", "/api/health")

    def get_state(self) -> Dict[str, Any]:
        return self._request("GET", "/api/state")

    def update_settings(self, **kwargs: Any) -> Dict[str, Any]:
        return self._request("POST", "/api/settings", payload=kwargs)

    def get_question(self, deck: str) -> Dict[str, Any]:
        return self._request("GET", "/api/question", params={"deck": deck})

    def submit_answer(
        self,
        deck: str,
        country_code: str,
        clicked_code: str = "",
        typed_text: str = "",
        give_up: bool = False,
        used_hint: bool = False,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/answer",
            payload={
                "deck": deck,
                "countryCode": country_code,
                "clickedCode": clicked_code,
                "typedText": typed_text,
                "giveUp": give_up,
                "usedHint": used_hint,
            },
        )

    def rate_card(self, deck: str, country_code: str, quality: int) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/rate",
            payload={"deck": deck, "countryCode": country_code, "quality": quality},
        )

    def get_stats(self) -> Dict[str, Any]:
        return self._request("GET", "/api/stats")

    def get_countries(self, region: str = "ALL", q: str = "") -> List[Dict[str, Any]]:
        return self._request("GET", "/api/countries", params={"region": region, "q": q})

    def export_geomaster(self) -> bytes:
        return self._request("GET", "/api/export/geomaster", raw=True)

    def import_geomaster(self, state_obj: Dict[str, Any], uid: str = "") -> Dict[str, Any]:
        params = {"uid": uid} if uid else None
        return self._request("POST", "/api/import/geomaster", payload=state_obj, params=params)

    def export_anki_csv(self) -> bytes:
        return self._request("GET", "/api/export/anki", raw=True)

    def reset_progress(self, uid: str = "") -> Dict[str, Any]:
        return self._request("POST", "/api/reset", payload={"uid": uid})

    def sync_merge(self, remote_state: Any, uid: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/api/sync/merge",
            payload={"uid": uid, "remoteState": remote_state},
        )


class FirebaseCloudClient:
    """
    Compatible with the GeoMaster web/Android Firebase project (geomaster-f790d).
    Uses Firebase Auth REST API + Cloud Firestore REST API so desktop progress
    syncs with the exact same users/{uid}/state/progress document.
    """

    API_KEY = "AIzaSyBS39tVKP0KbZ6e0NsncZTFrLnU78wsu_g"
    PROJECT_ID = "geomaster-f790d"

    def __init__(self, timeout: float = 10.0) -> None:
        self.timeout = timeout
        self.id_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.uid: Optional[str] = None
        self.email: Optional[str] = None

    @property
    def is_logged_in(self) -> bool:
        return bool(self.id_token and self.uid)

    def _json_post(self, url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        hdrs = {"Content-Type": "application/json; charset=utf-8"}
        if headers:
            hdrs.update(headers)
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=_SSL_CTX) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            try:
                err_msg = json.loads(body).get("error", {}).get("message", str(e))
            except Exception:
                err_msg = str(e)
            raise RuntimeError(self._translate_error(err_msg)) from e

    @staticmethod
    def _translate_error(msg: str) -> str:
        mapping = {
            "INVALID_EMAIL": "Некорректный формат email.",
            "EMAIL_NOT_FOUND": "Неверный email или пароль.",
            "INVALID_PASSWORD": "Неверный email или пароль.",
            "INVALID_LOGIN_CREDENTIALS": "Неверный email или пароль.",
            "EMAIL_EXISTS": "Аккаунт с таким email уже существует. Нажмите «Войти».",
            "WEAK_PASSWORD : Password should be at least 6 characters": "Пароль должен содержать минимум 6 символов.",
            "TOO_MANY_ATTEMPTS_TRY_LATER": "Слишком много попыток. Попробуйте позже.",
        }
        return mapping.get(msg, f"Ошибка Firebase: {msg}")

    def sign_in(self, email: str, password: str) -> Dict[str, Any]:
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={self.API_KEY}"
        res = self._json_post(url, {"email": email, "password": password, "returnSecureToken": True})
        self.id_token = res["idToken"]
        self.refresh_token = res.get("refreshToken")
        self.uid = res["localId"]
        self.email = res.get("email", email)
        return res

    def sign_up(self, email: str, password: str) -> Dict[str, Any]:
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={self.API_KEY}"
        res = self._json_post(url, {"email": email, "password": password, "returnSecureToken": True})
        self.id_token = res["idToken"]
        self.refresh_token = res.get("refreshToken")
        self.uid = res["localId"]
        self.email = res.get("email", email)
        return res

    def reset_password(self, email: str) -> Dict[str, Any]:
        url = f"https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key={self.API_KEY}"
        return self._json_post(url, {"requestType": "PASSWORD_RESET", "email": email})

    def sign_out(self) -> None:
        self.id_token = None
        self.refresh_token = None
        self.uid = None
        self.email = None

    def _doc_url(self) -> str:
        return (
            f"https://firestore.googleapis.com/v1/projects/{self.PROJECT_ID}"
            f"/databases/(default)/documents/users/{self.uid}/state/progress"
        )

    def pull_remote_state(self) -> Optional[Dict[str, Any]]:
        if not self.is_logged_in:
            return None
        req = urllib.request.Request(
            self._doc_url(),
            headers={"Authorization": f"Bearer {self.id_token}"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=_SSL_CTX) as resp:
                doc = json.loads(resp.read().decode("utf-8"))
            raw_str = doc.get("fields", {}).get("data", {}).get("stringValue", "")
            return json.loads(raw_str) if raw_str else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def push_state(self, state_obj: Dict[str, Any]) -> None:
        if not self.is_logged_in:
            return
        serialized = json.dumps(state_obj, ensure_ascii=False)
        updated_at = int(state_obj.get("updatedAt", 0))
        payload = {
            "fields": {
                "data": {"stringValue": serialized},
                "updatedAt": {"integerValue": str(updated_at)},
                "email": {"stringValue": self.email or ""},
            }
        }
        url = (
            self._doc_url()
            + "?updateMask.fieldPaths=data&updateMask.fieldPaths=updatedAt&updateMask.fieldPaths=email"
        )
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.id_token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="PATCH",
        )
        with urllib.request.urlopen(req, timeout=self.timeout, context=_SSL_CTX) as resp:
            resp.read()
