import logging
import threading
import time
import xml.etree.ElementTree as ET

import pandas as pd
import requests

logger = logging.getLogger(__name__)

# Fallback token lifetime (seconds) used when the token endpoint does not
# return an expires_in value.
DEFAULT_TOKEN_LIFETIME_SECONDS = 3600

# Refresh the cached token this many seconds before it actually expires.
TOKEN_REFRESH_MARGIN_SECONDS = 60


class TokenRequestError(Exception):
    """Raised when token retrieval fails."""


class APIRequestError(Exception):
    """Raised when the API call fails."""


class XMLParseError(Exception):
    """Raised when XML parsing fails."""


class RelaticsClient:
    """Client for making OAuth2 get requests to relatics.

    Client for making requests to relatics webservices. Will automatically request a
    token and subsequently do a get request to a webservice.

    The OAuth2 token is cached on the instance and reused until it expires, and
    all requests share a single ``requests.Session`` so that connections to
    Relatics are pooled instead of re-established for every request.

    Args:
        client_id (str): the OAUTH client id obtained from Relatics.
        client_secret (str): the OAUTH client secret obtained from Relatics.
        environment (str): The subdomain of relaticonline.
            In https://example.relaticsonline.com, example is the environment string.

    Returns:
        RelaticsClient (RelaticsClient): Class capable of doing get requests to
            webservices in the specified environment.
    """

    def __init__(self, client_id: str, client_secret: str, environment: str) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.environment = environment
        self._session = requests.Session()
        self._token_lock = threading.Lock()
        self._access_token: str | None = None
        self._token_type: str | None = None
        self._token_expires_at: float = 0.0

    def get_request(
        self,
        workspace_id: str,
        operation: str,
        parameters: dict[str, str] | None = None,
    ) -> ET.Element:
        """
        Executes a GET request to the Relatics DataExchange API.

        Args:
            workspace_id: Workspace identifier
            operation: API operation name
            parameters: Query parameters

        Returns:
            result: Parsed XML root element
        """
        api_endpoint = f"https://{self.environment}.relaticsonline.com/DataExchange/{workspace_id}/{operation}"
        headers = {"Content-Type": "application/json"}
        body = {"Parameters": parameters}

        api_response = self._send_with_auth("GET", api_endpoint, headers, json=body)

        if api_response.status_code != 200:
            raise APIRequestError(
                f"API request failed with status code {api_response.status_code}: "
                f"{api_response.text}"
            )

        try:
            return ET.fromstring(api_response.content)
        except ET.ParseError as e:
            raise XMLParseError("Invalid XML in API response") from e

    def post_request(
        self, workspace_id: str, operation: str, data: list[dict] | pd.DataFrame
    ) -> None:
        """
        Executes a POST request to the Relatics DataExchange API.

        Args:
            workspace_id: Workspace identifier
            operation: API operation name
            data: data to post
        """
        api_endpoint = f"https://{self.environment}.relaticsonline.com/DataExchange/{workspace_id}/{operation}"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if isinstance(data, pd.DataFrame):
            data = data.to_dict(orient="records")

        api_response = self._send_with_auth("POST", api_endpoint, headers, json=data)

        if api_response.status_code != 200:
            raise APIRequestError(
                f"API request failed with status code {api_response.status_code}: "
                f"{api_response.text}"
            )

    def _send_with_auth(
        self,
        method: str,
        api_endpoint: str,
        headers: dict[str, str],
        json: dict | list[dict],
    ) -> requests.Response:
        """Sends an authenticated request, retrying once with a fresh
        token when the API responds with 401.
        """
        for attempt in range(2):
            access_token, token_type = self._get_token()
            auth_headers = {
                **headers,
                "Authorization": f"{token_type} {access_token}",
            }

            try:
                response = self._session.request(
                    method, api_endpoint, headers=auth_headers, json=json, timeout=30
                )
            except requests.RequestException as e:
                raise APIRequestError(f"API Request failed: {str(e)}") from e

            if response.status_code == 401 and attempt == 0:
                logger.warning(
                    "Received 401 for %s; refreshing token and retrying once.",
                    api_endpoint,
                )
                self._invalidate_token()
                continue

            return response
        raise APIRequestError("Authentication failed after token refresh")


    def _get_token(self) -> tuple[str, str|None]:
        """Returns the cached OAuth2 token, requesting a new one when the
        cached token is missing or close to expiry.
        """
        with self._token_lock:
            if self._access_token is None or time.monotonic() >= self._token_expires_at:
                return self._request_token()

            return self._access_token, self._token_type

    def _request_token(self) -> tuple[str, str]:
        """Retrieves a new OAuth2 token and caches it."""
        token_endpoint = f"https://{self.environment}.relaticsonline.com/oauth2/token"

        headers = {"Content-Type": "application/x-www-form-urlencoded"}

        data = {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }

        try:
            token_response = self._session.post(
                token_endpoint, data=data, headers=headers, timeout=30
            )
        except requests.RequestException as e:
            raise TokenRequestError("Error while requesting token") from e

        if token_response.status_code != 200:
            raise TokenRequestError(
                f"Token request failed with status code {token_response.status_code}: "
                f"{token_response.text}"
            )

        token_json = token_response.json()
        access_token = token_json.get("access_token")
        token_type = token_json.get("token_type")

        if not access_token or not token_type:
            raise TokenRequestError("Missing access_token or token_type in response")

        lifetime = token_json.get("expires_in") or DEFAULT_TOKEN_LIFETIME_SECONDS
        refresh_after = max(lifetime - TOKEN_REFRESH_MARGIN_SECONDS, 0)
        self._access_token = access_token
        self._token_type = token_type
        self._token_expires_at = time.monotonic() + refresh_after

        return access_token, token_type

    def _invalidate_token(self) -> None:
        """Drops the cached token so the next request fetches a new one."""
        with self._token_lock:
            self._access_token = None
            self._token_type = None
            self._token_expires_at = 0.0
