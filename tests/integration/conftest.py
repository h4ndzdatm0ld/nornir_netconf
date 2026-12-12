"""Select the same integration tests for each router in the lab."""

import time

import pytest

from tests.conftest import skip_integration_tests
from tests.wait_for_netconf import lab_devices


@pytest.fixture(
    params=[pytest.param(name, marks=[] if name == "ceos" else [skip_integration_tests]) for name in lab_devices()]
)
def device_name(request):
    """Local cEOS-only runs skip the VM-backed devices."""
    return request.param


@pytest.fixture(autouse=True)
def space_iosxr_sessions(device_name):
    """XRv 6.1.3 can drop the SSH banner on back-to-back connections."""
    if device_name == "iosxr_rtr":
        time.sleep(3)
