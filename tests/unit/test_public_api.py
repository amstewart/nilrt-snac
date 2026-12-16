"""Tests that every module of the package declares its public names in __all__."""

import importlib
import pkgutil

import pytest

import nilrt_snac

MODULES = ["nilrt_snac"] + sorted(
    info.name for info in pkgutil.walk_packages(nilrt_snac.__path__, "nilrt_snac.")
)


@pytest.mark.parametrize("name", MODULES)
def test_module_declares_all(name):
    module = importlib.import_module(name)
    assert isinstance(module.__all__, list)
    assert module.__all__ == sorted(
        set(module.__all__)
    ), "__all__ must be sorted, without duplicates"
    for public in module.__all__:
        assert hasattr(module, public), f"{name}.__all__ lists {public!r}, which it doesn't define"
