"""The fixture behind helpers.control(): it only carries the item id into the test's name."""

from __future__ import annotations

import pytest


@pytest.fixture
def control_item(request: pytest.FixtureRequest) -> str:
    return request.param
