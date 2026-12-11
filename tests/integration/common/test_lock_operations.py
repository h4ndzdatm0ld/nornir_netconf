"""Test NETCONF locking with the cached connection and an explicit session."""

import pytest
from ncclient.manager import Manager
from ncclient.operations.rpc import RPCError

from nornir_netconf.plugins.helpers import RpcResult
from nornir_netconf.plugins.tasks import netconf_capabilities, netconf_lock
from tests.integration.replies import assert_ok


@pytest.mark.parametrize("session", ["cached", "explicit"])
def test_lock_unlock(nornir, device_name, session):
    nr = nornir.filter(name=device_name)
    datastore = nr.inventory.hosts[device_name]["lock_datastore"]
    manager = None
    if session == "explicit":
        capabilities = nr.run(netconf_capabilities)[device_name]
        assert not capabilities.failed, capabilities.exception
        manager = capabilities.result.manager
        if ":candidate" in capabilities.result.rpc:
            datastore = "candidate"

    locked = nr.run(netconf_lock, datastore=datastore, operation="lock", manager=manager)[device_name]
    assert not locked.failed, locked.exception
    try:
        assert isinstance(locked.result, RpcResult)
        assert isinstance(locked.result.manager, Manager)
        assert_ok(locked.result.rpc)
        if session == "explicit":
            assert locked.result.manager is manager
    finally:
        unlocked = nr.run(netconf_lock, datastore=datastore, operation="unlock", manager=manager)[device_name]
        assert not unlocked.failed, unlocked.exception
        assert_ok(unlocked.result.rpc)


def test_duplicate_lock(nornir, device_name):
    nr = nornir.filter(name=device_name)
    datastore = nr.inventory.hosts[device_name]["lock_datastore"]
    locked = nr.run(netconf_lock, datastore=datastore)[device_name]
    assert not locked.failed, locked.exception
    try:
        assert_ok(locked.result.rpc)
        duplicate = nr.run(netconf_lock, datastore=datastore)[device_name]
        assert duplicate.failed, "The device accepted a second lock on the same datastore"
        assert isinstance(duplicate.exception, RPCError), duplicate.exception
    finally:
        unlocked = nr.run(netconf_lock, datastore=datastore, operation="unlock", on_failed=True)[device_name]
        assert not unlocked.failed, unlocked.exception
        assert_ok(unlocked.result.rpc)
