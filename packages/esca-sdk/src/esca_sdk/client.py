import asyncio
import json
import time
import httpx
from typing import AsyncGenerator, Union, List, Dict, Optional, Any


class _ScopedTokenAuth(httpx.Auth):
    """
    Acts as one caller scope: issues a scoped token with the project API key, sends it on
    every request, renews it at 80% of its lifetime, and once more if the broker answers
    401 (token revoked, or the broker lost it). The API key itself is sent only to issue
    tokens. Token requests go through the same client (and transport) as everything else.
    """

    RENEW_AT = 0.8

    def __init__(self, api_key: str, base_url: str, scope: str, ttl_seconds: int):
        self._api_key, self._tokens_url, self._scope, self._ttl = api_key, f"{base_url}/storage/tokens", scope, ttl_seconds
        self._token: Optional[str] = None
        self._renew_after = 0.0
        self._lock = asyncio.Lock()

    def _issue_request(self) -> httpx.Request:
        return httpx.Request(
            "POST", self._tokens_url,
            json={"scope": self._scope, "ttl_seconds": self._ttl},
            headers={"Authorization": f"Bearer {self._api_key}"},
        )

    def _accept(self, response: httpx.Response, started: float) -> None:
        response.raise_for_status()
        self._token = response.json()["token"]
        self._renew_after = started + self._ttl * self.RENEW_AT

    async def async_auth_flow(self, request: httpx.Request) -> AsyncGenerator[httpx.Request, httpx.Response]:
        async with self._lock:  # one issue at a time, however many requests are waiting
            if self._token is None or time.monotonic() >= self._renew_after:
                started = time.monotonic()
                issued = yield self._issue_request()
                await issued.aread()
                self._accept(issued, started)
            token = self._token
        request.headers["Authorization"] = f"Bearer {token}"
        response = yield request
        if response.status_code == 401:
            async with self._lock:
                if self._token == token:  # nobody renewed it meanwhile
                    started = time.monotonic()
                    issued = yield self._issue_request()
                    await issued.aread()
                    self._accept(issued, started)
                token = self._token
            request.headers["Authorization"] = f"Bearer {token}"
            yield request


class EscaClient:
    """
    The main client for interacting with the Esca Broker.
    Provides methods for saving, loading, and manipulating data pointers across tiered storage.
    """
    def __init__(
        self,
        api_key: str,
        base_url: str = "http://localhost:8000/api/v1",
        verify_ssl: bool = True,
        scope: Optional[str] = None,
        token_ttl_seconds: int = 3600,
    ):
        """
        Initialize the Esca Client.

        Args:
            api_key: Your project-specific API key.
            base_url: The root URL of the Esca Broker service (defaults to v1).
            verify_ssl: Whether to verify SSL certificates for HTTPS requests.
            scope: Act as this caller scope (e.g. one end user): data is saved under it and
                only it (and the project's API keys) can read it. The client issues and renews
                a scoped token itself. None: act with the project key on the whole project.
            token_ttl_seconds: Lifetime of the scoped tokens it issues (60 s - 24 h).
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.verify_ssl = verify_ssl
        self.scope = scope
        if scope is None:
            self.client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                verify=self.verify_ssl
            )
        else:
            auth = _ScopedTokenAuth(api_key, self.base_url, scope, token_ttl_seconds)
            self.client = httpx.AsyncClient(base_url=self.base_url, auth=auth, verify=self.verify_ssl)
        
    async def save_data(
        self,
        payload: bytes,
        content_type: Optional[str] = None,
        ttl_seconds: Optional[int] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Saves raw binary data to the Esca Broker.
        The broker will automatically determine the optimal storage tier (Redis, MongoDB, or S3).

        Args:
            payload: The raw bytes to be stored.
            content_type: Media type of the payload (e.g. 'application/json'); returned on load.
            ttl_seconds: Expire the pointer after this many seconds (capped by project retention).
            meta: Small JSON-serializable provenance dict (at most 4 KB), e.g. the source tool.

        Returns:
            A dictionary containing the 'esca_id', the assigned storage 'tier', 'size_bytes',
            'content_type' and 'expires_at' (ISO 8601, or None).
        """
        headers = {}
        if content_type:
            headers["Content-Type"] = content_type
        if ttl_seconds is not None:
            headers["X-Esca-TTL-Seconds"] = str(ttl_seconds)
        if meta:
            headers["X-Esca-Meta"] = json.dumps(meta, separators=(",", ":"))
        response = await self.client.post("/storage/save", content=payload, headers=headers)
        response.raise_for_status()
        return response.json()
        
    async def load_head(self, esca_id: str) -> bytes:
        """
        Retrieves the full payload content associated with an Esca ID.

        Args:
            esca_id: The unique identifier for the data pointer.

        Returns:
            The raw binary content of the payload.
        """
        response = await self.client.get(f"/storage/{esca_id}")
        response.raise_for_status()
        return response.content
        
    async def query_sql(self, esca_id: str, sql: str) -> List[Dict[str, Any]]:
        """
        Executes a SQL query against a Parquet or CSV file stored in S3.

        Args:
            esca_id: The identifier of the S3-backed data pointer.
            sql: The SQL query string. Use 'data' as the table name.

        Returns:
            A list of rows, where each row is a dictionary of column names to values.
        """
        response = await self.client.post(f"/storage/{esca_id}/query", json={"sql": sql})
        response.raise_for_status()
        return response.json()

    async def profile_columns(self, esca_id: str) -> Dict[str, Dict[str, str]]:
        """
        Retrieves schema information and basic statistics for a structured file (Parquet/CSV).

        Args:
            esca_id: The identifier of the data pointer.

        Returns:
            A dictionary mapping column names to their metadata (type, count, etc.).
        """
        response = await self.client.get(f"/storage/{esca_id}/profile")
        response.raise_for_status()
        return response.json()

    async def regex_search(self, esca_id: str, pattern: str) -> List[str]:
        """
        Performs a regular expression search on a large text file in S3.

        Args:
            esca_id: The identifier of the text-based data pointer.
            pattern: The regex pattern to search for.

        Returns:
            A list of lines matching the specified pattern.
        """
        response = await self.client.post(f"/storage/{esca_id}/search", json={"pattern": pattern})
        response.raise_for_status()
        return response.json()

    async def project_fields(self, esca_id: str, fields: List[str]) -> Dict[str, Any]:
        """
        Retrieves only specific fields from a large JSON document using dot-notation.

        Args:
            esca_id: The identifier of the JSON-backed data pointer.
            fields: A list of field paths to include in the result (e.g., ["user.id", "status"]).

        Returns:
            A dictionary containing only the requested fields.
        """
        response = await self.client.post(f"/storage/{esca_id}/project", json={"fields": fields})
        response.raise_for_status()
        return response.json()

    async def patch_document(self, esca_id: str, patch: Dict[str, Any]) -> Dict[str, str]:
        """
        Applies an in-place update to a JSON document using MongoDB update operators or JSON Patch.

        Args:
            esca_id: The identifier of the JSON document.
            patch: The update command (e.g., {"$set": {"key": "value"}}) or a JSON Patch array.

        Returns:
            A status dictionary indicating success.
        """
        response = await self.client.post(f"/storage/{esca_id}/patch", json={"patch": patch})
        response.raise_for_status()
        return response.json()

    async def slice_array(self, esca_id: str, field: str, start: int = 0, end: int = 10, filter_query: Optional[Dict[str, Any]] = None) -> List[Any]:
        """
        Retrieves a sub-range of an array field from a JSON document.

        Args:
            esca_id: The identifier of the JSON document.
            field: The path to the array field to slice.
            start: The starting index (inclusive).
            end: The ending index (exclusive).
            filter_query: An optional MongoDB-style filter to apply to the array elements.

        Returns:
            The sliced list of elements.
        """
        payload = {"field": field, "start": start, "end": end}
        if filter_query:
            payload["filter"] = filter_query
        response = await self.client.post(f"/storage/{esca_id}/slice", json=payload)
        response.raise_for_status()
        return response.json()

    async def aggregate(self, esca_id: str, pipeline: List[Dict[str, Any]]) -> List[Any]:
        """
        Performs a MongoDB aggregation pipeline on a JSON document.

        Args:
            esca_id: The identifier of the JSON document.
            pipeline: A list of aggregation stages (e.g., [{"$match": {...}}, {"$group": {...}}]).

        Returns:
            The result of the aggregation pipeline.
        """
        response = await self.client.post(f"/storage/{esca_id}/aggregate", json={"pipeline": pipeline})
        response.raise_for_status()
        return response.json()

    async def validate_schema(self, esca_id: str, schema: Dict[str, Any]) -> Dict[str, Union[bool, List[str]]]:
        """
        Validates a JSON document against a provided JSON Schema.

        Args:
            esca_id: The identifier of the JSON document.
            schema: The JSON Schema to validate against.

        Returns:
            A dictionary with 'valid' (bool) and optionally 'errors' (list of strings).
        """
        response = await self.client.post(f"/storage/{esca_id}/validate", json={"schema": schema})
        response.raise_for_status()
        return response.json()

    async def to_markdown(self, esca_id: str, fields: Optional[List[str]] = None) -> Dict[str, str]:
        """
        Converts a JSON array or document into a clean Markdown table.

        Args:
            esca_id: The identifier of the data pointer.
            fields: Optional list of fields to include as columns in the table.

        Returns:
            A dictionary containing the generated 'markdown' string.
        """
        payload = {}
        if fields:
            payload["fields"] = fields
        response = await self.client.post(f"/storage/{esca_id}/markdown", json=payload)
        response.raise_for_status()
        return response.json()

    async def diff_documents(self, esca_id: str, other_id: str) -> Dict[str, Any]:
        """
        Calculates the difference between two JSON documents.

        Args:
            esca_id: The first document identifier.
            other_id: The second document identifier to compare against.

        Returns:
            A dictionary describing the changes between the two documents.
        """
        response = await self.client.post(f"/storage/{esca_id}/diff", json={"other_id": other_id})
        response.raise_for_status()
        return response.json()

    async def copy_pointer(self, esca_id: str) -> Dict[str, str]:
        """
        Copies an existing data pointer into the user's current project.
        Useful for gaining write access to a read-only pointer shared by others.

        Args:
            esca_id: The identifier of the pointer to copy.

        Returns:
            A dictionary containing the new 'esca_id'.
        """
        response = await self.client.post(f"/storage/{esca_id}/copy")
        response.raise_for_status()
        return response.json()

    async def execute_code(self, esca_id: str, code: str) -> Dict[str, Any]:
        """
        Executes Python code in a secure container, with the data payload
        associated with esca_id automatically available via the get_data() function.

        Args:
            esca_id: The identifier of the data pointer to process.
            code: The Python code to execute.

        Returns:
            A dictionary containing 'success', 'stdout', 'stderr', and 'logs'.
        """
        payload = {
            "esca_id": esca_id,
            "code": code
        }
        
        # We use the unified proxy endpoint
        response = await self.client.post("/compute/execute", json=payload)
        response.raise_for_status()
        return response.json()

    # ── Tier-independent operations (work on every storage tier) ──────────────
    # Errors raise httpx.HTTPStatusError; the response JSON's "detail" is
    # {"code": ..., "message": ...} (e.g. PATH_NO_MATCH, INVALID_SQL, RESULT_TOO_LARGE).

    async def describe(self, esca_id: str, detail: str = "full") -> Dict[str, Any]:
        """Lifecycle metadata, plus (detail="full") type, records path, record count and per-field
        statistics. detail="metadata" never reads the payload."""
        return await self._op("GET", f"/storage/{esca_id}/describe?detail={detail}")

    async def select(self, esca_id: str, path: str = "$", max_bytes: int = 256_000) -> Any:
        """The value at a JSONPath (a list of matches for wildcard/filter/slice paths)."""
        return (await self._op("POST", f"/storage/{esca_id}/select", {"path": path, "max_bytes": max_bytes}))["value"]

    async def peek(self, esca_id: str, path: Optional[str] = None, cursor: int = 0, limit: int = 50, max_bytes: int = 32_000) -> Dict[str, Any]:
        """A page of items/entries/rows/lines that fits max_bytes, with next_cursor."""
        return await self._op("POST", f"/storage/{esca_id}/peek", {"path": path, "cursor": cursor, "limit": limit, "max_bytes": max_bytes})

    async def find(self, esca_id: str, pattern: str, path: Optional[str] = None, max_matches: int = 50) -> Dict[str, Any]:
        """RE2 regular-expression matches with their locations."""
        return await self._op("POST", f"/storage/{esca_id}/find", {"pattern": pattern, "path": path, "max_matches": max_matches})

    async def sql(self, esca_id: str, sql: str, path: Optional[str] = None, max_rows: int = 200, max_bytes: int = 256_000,
                  tables: Optional[Dict[str, Dict[str, Optional[str]]]] = None) -> Dict[str, Any]:
        """One read-only SELECT over the records as table `data`: {columns, rows, truncated, records_path}.
        tables: further pointers as tables by name, {"b": {"esca_id": ..., "path": None}} (joins, differences)."""
        body: Dict[str, Any] = {"sql": sql, "path": path, "max_rows": max_rows, "max_bytes": max_bytes}
        if tables:
            body["tables"] = tables
        return await self._op("POST", f"/storage/{esca_id}/sql", body)

    async def derive(self, esca_id: str, op: str, expression: Any, path: Optional[str] = None,
                     tables: Optional[Dict[str, Dict[str, Optional[str]]]] = None) -> Dict[str, Any]:
        """Store the result of select/jmespath/json_patch/sql as a new pointer (parent unchanged)."""
        body: Dict[str, Any] = {"op": op, "expression": expression, "path": path}
        if tables:
            body["tables"] = tables
        return await self._op("POST", f"/storage/{esca_id}/derive", body)

    async def delete(self, esca_id: str) -> Dict[str, Any]:
        """Delete a pointer and its payload (a scoped client only its own scope's)."""
        return await self._op("DELETE", f"/storage/{esca_id}")

    # ── Caller scopes (with a project API key) ──────────────────────────────────

    async def issue_token(self, scope: str, ttl_seconds: int = 3600) -> Dict[str, Any]:
        """Issue a token for one caller scope: {token, token_id, scope, expires_at}. Needs a project key."""
        return await self._op("POST", "/storage/tokens", {"scope": scope, "ttl_seconds": ttl_seconds})

    async def revoke_token(self, token_id: str) -> Dict[str, Any]:
        """Revoke a scoped token of this project; it stops working immediately."""
        return await self._op("DELETE", f"/storage/tokens/{token_id}")

    async def _op(self, method: str, url: str, body: Optional[Dict[str, Any]] = None) -> Any:
        response = await self.client.request(method, url, json=body)
        response.raise_for_status()
        return response.json()

    async def close(self) -> None:
        """
        Closes the underlying HTTP client and releases resources.
        """
        await self.client.aclose()
