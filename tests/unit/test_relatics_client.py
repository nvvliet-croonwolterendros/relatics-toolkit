import time
from unittest.mock import MagicMock

import pytest
import requests

from relatics_toolkit.ingestion.relatics_client import (
    APIRequestError,
    RelaticsClient,
    TokenRequestError,
)


def make_response(status_code=200, json_data=None, content=b"<root/>", text=""):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = json_data if json_data is not None else {}
    response.content = content
    response.text = text
    return response


def make_token_response(access_token="token-1", expires_in=3600):
    return make_response(
        json_data={
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": expires_in,
        }
    )


@pytest.fixture()
def client():
    return RelaticsClient("client-id", "client-secret", "test")


@pytest.fixture()
def session(mocker, client):
    session = mocker.MagicMock()
    session.post.return_value = make_token_response()
    session.request.return_value = make_response()
    client._session = session
    return session


def test_token_is_requested_once_for_multiple_data_requests(client, session):
    client.get_request("ws", "op1", {"a": "1"})
    client.get_request("ws", "op2", {"a": "2"})
    client.get_request("ws", "op3", {"a": "3"})

    assert session.post.call_count == 1
    assert session.request.call_count == 3
    for call in session.request.call_args_list:
        assert call.kwargs["headers"]["Authorization"] == "Bearer token-1"


def test_post_request_shares_cached_token_with_get_requests(client, session):
    client.post_request("ws", "op", [{"a": 1}])
    client.get_request("ws", "op")

    assert session.post.call_count == 1
    assert session.request.call_count == 2


def test_token_is_refreshed_after_expiry(client, session):
    client.get_request("ws", "op")
    client._token_expires_at = time.monotonic() - 1

    client.get_request("ws", "op")

    assert session.post.call_count == 2


def test_missing_expires_in_falls_back_to_default_lifetime(client, session):
    session.post.return_value = make_response(
        json_data={"access_token": "token-1", "token_type": "Bearer"}
    )

    client.get_request("ws", "op")

    assert client._token_expires_at > 0


def test_401_refreshes_token_and_retries_once(client, session):
    session.request.side_effect = [
        make_response(status_code=401, text="Unauthorized"),
        make_response(),
    ]
    session.post.side_effect = [
        make_token_response("token-1"),
        make_token_response("token-2"),
    ]

    client.get_request("ws", "op")

    assert session.post.call_count == 2
    assert session.request.call_count == 2
    retried_headers = session.request.call_args_list[1].kwargs["headers"]
    assert retried_headers["Authorization"] == "Bearer token-2"


def test_persistent_401_raises_after_single_retry(client, session):
    session.request.return_value = make_response(status_code=401, text="Unauthorized")

    with pytest.raises(APIRequestError):
        client.get_request("ws", "op")

    assert session.request.call_count == 2


def test_non_401_error_is_not_retried(client, session):
    session.request.return_value = make_response(status_code=500, text="Server error")

    with pytest.raises(APIRequestError):
        client.get_request("ws", "op")

    assert session.request.call_count == 1


def test_timeout_is_passed_to_requests(client, session):
    client.get_request("ws", "op")

    assert session.post.call_args.kwargs["timeout"] == 30
    assert session.request.call_args.kwargs["timeout"] == 30


@pytest.mark.parametrize(
    "error", [requests.ConnectionError("boom"), requests.ReadTimeout("boom")]
)
def test_connection_error_raises_api_request_error(client, session, error):
    session.request.side_effect = error

    with pytest.raises(APIRequestError):
        client.get_request("ws", "op")


def test_token_request_failure_raises_token_request_error(client, session):
    session.post.return_value = make_response(status_code=400, text="bad client")

    with pytest.raises(TokenRequestError):
        client.get_request("ws", "op")


def test_close_closes_session(client, mocker):
    session = mocker.MagicMock()
    client._session = session

    client.close()

    session.close.assert_called_once()
