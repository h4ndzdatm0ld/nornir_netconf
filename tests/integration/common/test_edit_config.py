"""Edit a real configuration leaf and verify it in each router's running datastore."""

import os

import pytest

from nornir_netconf.plugins.tasks import (
    netconf_capabilities,
    netconf_commit,
    netconf_edit_config,
    netconf_get_config,
    netconf_rpc,
    netconf_validate,
)
from tests.integration.config_edits import CONFIG_EDITS, SROS_RUNNING_ONLY, SROS_SERVICE_PATH, SROS_VPRN_PATH
from tests.integration.replies import assert_ok, reply_data


def run_rpc(nr, device, task, **kwargs):
    result = nr.run(task=task, **kwargs)[device]
    assert not result.failed, result.exception
    return result.result.rpc


@pytest.mark.parametrize("method", ["task", "rpc"])
def test_edit_running_config(nornir, device_name, method):
    """Both edit interfaces must change a value and expose it in get-config."""
    nr = nornir.filter(name=device_name)
    edit = CONFIG_EDITS[device_name]
    before = reply_data(run_rpc(nr, device_name, netconf_get_config, source="running").data_xml)
    current = before.findtext(edit.readback_path)
    value = next(option for option in edit.values if option != current)
    config = edit.template.format(value=value)

    if device_name == "nokia_rtr" and os.environ.get("SROS_EPHEMERAL_LAB") == "1":
        # The ephemeral guest's TFTP startup store is unavailable. Keep the edit in running.
        assert_ok(run_rpc(nr, device_name, netconf_edit_config, config=SROS_RUNNING_ONLY, target=edit.target))

    if method == "task":
        assert_ok(run_rpc(nr, device_name, netconf_edit_config, config=config, target=edit.target))
    else:
        payload = (
            '<edit-config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">'
            f"<target><{edit.target}/></target>{config}</edit-config>"
        )
        assert_ok(run_rpc(nr, device_name, netconf_rpc, payload=payload))

    if ":validate" in run_rpc(nr, device_name, netconf_capabilities):
        assert_ok(run_rpc(nr, device_name, netconf_validate, source=edit.target))
    if edit.target == "candidate":
        assert_ok(run_rpc(nr, device_name, netconf_commit))

    running = run_rpc(nr, device_name, netconf_get_config, source="running").data_xml
    after = reply_data(running)
    assert after.findtext(edit.readback_path) == value
    if device_name == "nokia_rtr":
        assert after.find(SROS_SERVICE_PATH + "/{*}customer[{*}customer-name='AVIFI-CO']") is not None
        assert after.findtext(SROS_VPRN_PATH + "/{*}service-name") == "AVIFI"
