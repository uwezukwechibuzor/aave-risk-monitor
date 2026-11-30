"""Tests for the RPC call budget and the indexer staleness check in /health."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from risk.rpc import EthRPC, RPCBudgetExceeded


def test_budget_exceeded_after_max_calls() -> None:
    rpc = EthRPC(url="http://unused", max_calls=3)
    for _ in range(3):
        rpc._check_budget()
    with pytest.raises(RPCBudgetExceeded):
        rpc._check_budget()


def test_reset_budget_allows_further_calls() -> None:
    """A long-running service must recover once it starts a new pass."""
    rpc = EthRPC(url="http://unused", max_calls=3)
    for _ in range(3):
        rpc._check_budget()
    with pytest.raises(RPCBudgetExceeded):
        rpc._check_budget()

    rpc.reset_budget()
    assert rpc.call_count == 0
    for _ in range(3):
        rpc._check_budget()


def test_indexer_stale_detection(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://risk:risk@localhost:5432/risk")
    from risk.config import get_settings

    get_settings.cache_clear()
    from risk.api.app import _indexer_is_stale

    now = datetime(2026, 11, 29, 23, 0, tzinfo=UTC)
    assert _indexer_is_stale(None, now, 300)
    assert not _indexer_is_stale(now - timedelta(seconds=60), now, 300)
    assert _indexer_is_stale(now - timedelta(seconds=301), now, 300)
    # The real outage: last update ~25h before the check.
    assert _indexer_is_stale(now - timedelta(hours=25), now, 300)
