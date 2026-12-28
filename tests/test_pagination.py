"""Regression tests for argument forwarding in paginated endpoints."""

from typing import Any

import pytest

from pulsechain.client import Client
from pulsechain.exceptions import PulseChainBadParamException
from pulsechain.req_handler import APIRequestHandler


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    """Record requests instead of sending them."""
    recorded: list[tuple[str, dict[str, Any]]] = []

    def fake_get(self: APIRequestHandler, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        recorded.append((path, dict(params or {})))
        return {"items": [], "next_page_params": None}

    monkeypatch.setattr(APIRequestHandler, "get", fake_get)
    return recorded


@pytest.mark.parametrize(
    ("client_name", "method", "kwargs", "path", "params"),
    [
        ("tokens", "get_tokens", {"name_query": "PLS"}, "tokens", {"q": "PLS"}),
        (
            "tokens",
            "get_tokens",
            {"name_query": "PLS", "token_type": ["ERC-20"]},
            "tokens",
            {"q": "PLS", "type": "ERC-20"},
        ),
        (
            "transactions",
            "get_transactions",
            {"txn_filter": ["pending"], "txn_type": ["coin_transfer"], "method": ["approve"]},
            "transactions",
            {"filter": "pending", "type": "coin_transfer", "method": "approve"},
        ),
        (
            "addresses",
            "get_transactions",
            {"address": "0x1", "txn_filter": "to"},
            "addresses/0x1/transactions",
            {"filter": "to"},
        ),
        (
            "addresses",
            "get_token_transfers",
            {"address": "0x1", "token_type": ["ERC-721"], "txn_filter": "from", "token": "0x2"},
            "addresses/0x1/token-transfers",
            {"type": "ERC-721", "filter": "from", "token": "0x2"},
        ),
        (
            "addresses",
            "get_tokens",
            {"address": "0x1", "token_type": ["ERC-20"]},
            "addresses/0x1/tokens",
            {"type": "ERC-20"},
        ),
        ("blocks", "get_blocks", {"block_type": ["uncle"]}, "blocks", {"type": "uncle"}),
        (
            "smart_contracts",
            "get_smart_contracts",
            {"query": "pulse", "contract_filters": ["vyper"]},
            "smart-contracts",
            {"q": "pulse", "filter": "vyper"},
        ),
        ("search", "search", {"query": "pulse"}, "search", {"q": "pulse"}),
    ],
)
def test_keyword_arguments_reach_the_api(
    calls: list[tuple[str, dict[str, Any]]],
    client_name: str,
    method: str,
    kwargs: dict[str, Any],
    path: str,
    params: dict[str, Any],
) -> None:
    next_page = {"items_count": 50}

    getattr(getattr(Client(), client_name), method)(**kwargs)
    getattr(getattr(Client(), client_name), method)(**kwargs, next_page_params=next_page)

    assert calls == [(path, params), (path, {"items_count": 50, **params})]
    assert next_page == {"items_count": 50}


def test_last_page_params_are_accepted(calls: list[tuple[str, dict[str, Any]]]) -> None:
    Client().blocks.get_blocks(next_page_params=None)
    assert calls == [("blocks", {})]


@pytest.mark.parametrize("txn_filter", [["bogus"], ["pending", "validated"]])
def test_unsupported_txn_filter_is_rejected(calls: list[tuple[str, dict[str, Any]]], txn_filter: list[str]) -> None:
    with pytest.raises(PulseChainBadParamException):
        Client().transactions.get_transactions(txn_filter=txn_filter)
    assert calls == []
