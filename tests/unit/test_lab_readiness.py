"""Test the CI readiness check without opening any network connections."""

import io
import json
from collections import Counter
from unittest.mock import MagicMock, patch

import pytest

from tests import wait_for_netconf


@pytest.fixture
def lab_networks(nornir, monkeypatch):
    """Simulate Docker network inspect using the test inventory."""
    monkeypatch.delenv("NETCONF_SKIP_XR", raising=False)
    containers = {
        name: {"Name": container, "IPv4Address": f"{nornir.inventory.hosts[name].hostname}/24"}
        for name, container in wait_for_netconf.CONTAINERS.items()
    }
    return [{"Containers": containers}]


@patch("ncclient.manager.connect_ssh")
def test_unexpected_address_stops_before_login(ssh, lab_networks, monkeypatch):
    lab_networks[0]["Containers"]["iosxr_rtr"]["IPv4Address"] = "192.0.2.1/24"
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(lab_networks)))
    with pytest.raises(SystemExit, match="Refusing to contact iosxr_rtr"):
        wait_for_netconf.main()
    ssh.assert_not_called()


@patch("tests.wait_for_netconf.time.sleep", side_effect=[None])
@patch("ncclient.manager.connect_ssh")
def test_retry_only_booting_router(ssh, sleep, lab_networks, nornir, monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(lab_networks)))
    booting = nornir.inventory.hosts["iosxr_rtr"].hostname
    attempts = Counter()
    sessions = []

    def connect(host, **kwargs):
        attempts[host] += 1
        if host == booting and attempts[host] == 1:
            raise TimeoutError("NETCONF still starting")
        session = MagicMock(server_capabilities=["urn:ietf:params:netconf:base:1.0"])
        sessions.append(session)
        return session

    ssh.side_effect = connect
    wait_for_netconf.main()
    sleep.assert_called_once_with(15)
    expected = Counter(nornir.inventory.hosts[name].hostname for name in wait_for_netconf.CONTAINERS)
    expected[booting] += 1
    assert attempts == expected
    assert all(call.kwargs["timeout"] == wait_for_netconf.PROBE_TIMEOUT for call in ssh.call_args_list)
    assert any(call.kwargs["device_params"]["name"] == "sros" for call in ssh.call_args_list)
    for session in sessions:
        session.close_session.assert_called_once_with()


@patch("ncclient.manager.connect_ssh")
def test_amd_fallback_checks_only_remaining_routers(ssh, lab_networks, nornir, monkeypatch):
    monkeypatch.setenv("NETCONF_SKIP_XR", "1")
    del lab_networks[0]["Containers"]["iosxr_rtr"]
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(lab_networks)))
    ssh.return_value = MagicMock(server_capabilities=["urn:ietf:params:netconf:base:1.0"])
    wait_for_netconf.main()
    expected = {"ceos", "iosxe_rtr", "nokia_rtr"}
    assert {call.kwargs["host"] for call in ssh.call_args_list} == {
        nornir.inventory.hosts[name].hostname for name in expected
    }


@patch("ncclient.manager.connect_ssh")
def test_amd_fallback_still_requires_iosxe(ssh, lab_networks, monkeypatch):
    monkeypatch.setenv("NETCONF_SKIP_XR", "1")
    del lab_networks[0]["Containers"]["iosxe_rtr"]
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(lab_networks)))
    with pytest.raises(SystemExit, match="Refusing to contact iosxe_rtr"):
        wait_for_netconf.main()
    ssh.assert_not_called()
