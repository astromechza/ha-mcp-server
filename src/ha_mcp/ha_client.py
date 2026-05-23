"""Home Assistant REST API client."""

from __future__ import annotations

import httpx


class HAError(Exception):
    """Signals a failed Home Assistant API call."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"Home Assistant returned {status_code}: {message}")


class HAClient:
    """Communicates with the Home Assistant REST API.

    Uses long-lived access token authentication.
    """

    def __init__(self, base_url: str, token: str) -> None:
        """Create a client pointed at *base_url* and authenticated with *token*."""
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def _raise_for_status(self, response: httpx.Response) -> None:
        """Raise HAError for any non-2xx response with a sanitized message."""
        if response.is_success:
            return
        phrases: dict[int, str] = {
            400: "bad request",
            401: "unauthorized – check your token",
            403: "forbidden",
            404: "entity or service not found",
            405: "method not allowed",
            500: "internal Home Assistant error",
        }
        phrase = phrases.get(response.status_code, "unexpected error")
        raise HAError(response.status_code, phrase)

    async def get_state(self, entity_id: str) -> dict:
        """Return the current state object for *entity_id*.

        Raises HAError on any non-2xx response.
        """
        url = f"{self._base_url}/api/states/{entity_id}"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self._headers)
        self._raise_for_status(response)
        return response.json()

    async def call_service(self, domain: str, service: str, data: dict, return_response: bool = False) -> object:
        """Call a Home Assistant service and return the response payload.

        Posts *data* to /api/services/{domain}/{service}. When *return_response*
        is True, appends ``?return_response=true`` so HA returns service response
        data — only set this for services that support responses (e.g.
        ``weather.get_forecasts``); HA returns 400 for services that don't.
        Raises HAError on any non-2xx response.
        """
        url = f"{self._base_url}/api/services/{domain}/{service}"
        params = {"return_response": "true"} if return_response else {}
        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=self._headers, json=data, params=params)
        self._raise_for_status(response)
        return response.json()

    async def get_all_states(self) -> list[dict]:
        """Return state objects for every entity in Home Assistant.

        Raises HAError on any non-2xx response.
        """
        url = f"{self._base_url}/api/states"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self._headers)
        self._raise_for_status(response)
        return response.json()

    async def _render_template(self, template: str) -> str:
        """Render a Jinja2 template via the Home Assistant /api/template endpoint.

        Returns the rendered string. Raises HAError on any non-2xx response or
        if HA returns a template render error in the response body.

        **Do not expose this method directly as an MCP tool** — callers must
        validate any user-supplied values interpolated into the template to
        prevent Jinja2 injection.
        """
        url = f"{self._base_url}/api/template"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, headers=self._headers, json={"template": template})
        self._raise_for_status(response)
        text = response.text
        if text.startswith("Template render error"):
            raise HAError(200, f"template error: {text}")
        return text

    async def get_all_services(self) -> list[dict]:
        """Return service descriptors for every domain in Home Assistant.

        Each element has ``domain`` (str) and ``services`` (dict mapping service
        name to its descriptor). Raises HAError on any non-2xx response.
        """
        url = f"{self._base_url}/api/services"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self._headers)
        self._raise_for_status(response)
        return response.json()
