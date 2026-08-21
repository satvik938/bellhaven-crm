from typing import Any

import requests

from config import CRM_API_TOKEN, CRM_BASE_URL, REQUEST_TIMEOUT

class CRMError(RuntimeError):
    pass

class CRMClient:
    def __init__(self) -> None:
        if not CRM_API_TOKEN:
            raise CRMError(
                "CRM_API_TOKEN is missing. Copy .env.example to .env and paste your token there."
            )
        self.base = CRM_BASE_URL
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {CRM_API_TOKEN}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        })

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base}/{path.lstrip('/')}"
        r = self.session.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
        if not r.ok:
            raise CRMError(f"{method} {url} -> {r.status_code}: {r.text[:1000]}")
        return r

    @staticmethod
    def _items(payload: Any) -> list[dict]:
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, dict):
            return []
        for key in ("items", "accounts", "results", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        # Sometimes data itself is nested.
        data = payload.get("data")
        if isinstance(data, dict):
            for key in ("items", "accounts", "results"):
                if isinstance(data.get(key), list):
                    return data[key]
        return []

    def list_accounts(self, q: str | None = None) -> list[dict]:
        all_rows = []
        page = 1
        page_size = 50

        while True:
            params = {
                "page": page,
                "page_size": page_size,
            }

            if q:
                params["q"] = q

            payload = self._request(
                "GET",
                "/accounts",
                params=params
            ).json()

            rows = self._items(payload)

            if not rows:
                break

            all_rows.extend(rows)

            if len(rows) < page_size:
                break

            page += 1

    # Deduplicate by account_id
        deduped = {}

        for row in all_rows:
            account_id = row.get("account_id")

            if account_id:
                deduped[str(account_id)] = row

        return list(deduped.values())
    def get_account(self, account_id: str | int) -> dict:
        return self._request("GET", f"/accounts/{account_id}").json()

    def create_account(self, payload: dict) -> dict:
        return self._request("POST", "/accounts", json=payload).json()

    def update_account(self, account_id: str | int, payload: dict) -> dict:
        # PATCH is the normal partial-update convention for this assessment.
        # If their sandbox happens to expose PUT instead, the error will make that obvious.
        return self._request("PATCH", f"/accounts/{account_id}", json=payload).json()

    def search_accounts(self, q: str) -> list[dict]:
        return self.list_accounts(q=q)
