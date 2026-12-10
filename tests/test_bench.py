"""Benchmark configuration must fail before starting isolated game processes."""

from types import SimpleNamespace

import pytest

from autopilot import account
from bench import run_autopilot


def test_benchmark_requires_a_valid_host_jev_configuration(own_preferences, tmp_path):
    with pytest.raises(account.JevConfigError) as error:
        run_autopilot.run_one({"id": "case", "prompt": "test"}, SimpleNamespace(), str(tmp_path))
    assert str(own_preferences) in str(error.value)
    assert "jev" in str(error.value)
    assert not (tmp_path / "case").exists()
