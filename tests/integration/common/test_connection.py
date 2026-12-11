"""Exercise default, global and per-host SSH configuration on every platform."""

import pytest
from ncclient.capabilities import Capabilities

from nornir_netconf.plugins.tasks import netconf_capabilities


@pytest.mark.parametrize("ssh_config", ["default", "missing", "global", "host"])
def test_ssh_configuration(nornir, device_name, tmp_path, ssh_config):
    nr = nornir.filter(name=device_name)
    path = tmp_path / "ssh_config"
    if ssh_config in ("global", "host"):
        path.write_text("# NETCONF integration test\n", encoding="utf-8")
    if ssh_config in ("missing", "global"):
        nr.config.ssh.config_file = str(path)
    elif ssh_config == "host":
        host = nr.inventory.hosts[device_name]
        options = host.get_connection_parameters("netconf")
        options.extras = {**(options.extras or {}), "ssh_config": str(path)}
        host.connection_options["netconf"] = options

    response = nr.run(netconf_capabilities)[device_name]
    assert not response.failed, response.exception
    assert isinstance(response.result.rpc, Capabilities)
    assert "urn:ietf:params:netconf:base:1.0" in response.result.rpc
