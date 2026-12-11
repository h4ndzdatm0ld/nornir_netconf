"""Select the same integration tests for each router in the lab."""

import pytest

from tests.conftest import skip_integration_tests
from tests.wait_for_netconf import CONTAINERS


@pytest.fixture(
    params=[pytest.param(name, marks=[] if name == "ceos" else [skip_integration_tests]) for name in CONTAINERS]
)
def device_name(request):
    """Local cEOS-only runs skip the VM-backed devices."""
    return request.param
