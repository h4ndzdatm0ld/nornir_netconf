"""Exercise the same NETCONF reads against each router using its YANG models."""

from typing import NamedTuple

from ncclient.operations.rpc import RPCError

from nornir_netconf.plugins.tasks import netconf_get, netconf_get_config
from tests.integration.replies import reply_data


class Subtree(NamedTuple):
    """A subtree filter and a leaf expected in its reply."""

    xml: str
    leaf: str
    expected: str


GET_SUBTREES = {
    "ceos": Subtree("<acl><state/></acl>", "acl/state/counter-capability", "AGGREGATE_ONLY"),
    "iosxe_rtr": Subtree(
        '<native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native"><ip><domain/></ip></native>',
        "native/ip/domain/name",
        "example.com",
    ),
    "iosxr_rtr": Subtree(
        '<interfaces xmlns="http://openconfig.net/yang/interfaces">'
        "<interface><name>MgmtEth0/0/CPU0/0</name></interface></interfaces>",
        "interfaces/interface/state/enabled",
        "true",
    ),
    "nokia_rtr": Subtree(
        '<state xmlns="urn:nokia.com:sros:ns:yang:sr:state"><card><slot-number>1</slot-number></card></state>',
        "state/card/hardware-data/part-number",
        "85f24527c381450e926892441835ad7f",
    ),
}

CONFIG_SUBTREES = {
    "ceos": Subtree(
        "<interfaces><interface><name>Management1</name></interface></interfaces>",
        "interfaces/interface/name",
        "Management1",
    ),
    "iosxe_rtr": Subtree(
        '<interfaces xmlns="urn:ietf:params:xml:ns:yang:ietf-interfaces">'
        "<interface><name>GigabitEthernet1</name></interface></interfaces>",
        "interfaces/interface/ipv4/address/ip",
        "10.0.0.15",
    ),
    "iosxr_rtr": Subtree(
        '<interfaces xmlns="http://openconfig.net/yang/interfaces"/>',
        "interfaces/interface/name",
        "MgmtEth0/0/CPU0/0",
    ),
    "nokia_rtr": Subtree(
        '<configure xmlns="urn:nokia.com:sros:ns:yang:sr:conf"><card/></configure>',
        "configure/card/mda/mda-type",
        "me12-100gb-qsfp28",
    ),
}

RUNNING_LEAVES = {
    "ceos": ("system/config/hostname", "ceos"),
    "iosxe_rtr": ("native/hostname", "vr-csr-1"),
    "iosxr_rtr": ("interfaces/interface/name", "MgmtEth0/0/CPU0/0"),
    "nokia_rtr": ("configure/card/mda/mda-type", "me12-100gb-qsfp28"),
}


def assert_reply_leaf(result, device_name, leaf, expected):
    host_result = result[device_name]
    assert not host_result.failed, host_result.exception
    data = reply_data(host_result.result.rpc.data_xml)
    path = "/".join(f"{{*}}{name}" for name in leaf.split("/"))
    assert expected in [node.text for node in data.findall(path)], f"{device_name}: missing {leaf}={expected!r}"


def test_get(nornir, device_name):
    """Check the running leaf or XRv's explicit rejection of an unfiltered get."""
    nr = nornir.filter(name=device_name)
    if device_name == "iosxe_rtr":
        # The CSR times out enumerating all operational state. Bound the read to native configuration.
        result = nr.run(
            netconf_get, path='<native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native"/>', filter_type="subtree"
        )
    else:
        result = nr.run(netconf_get)
    if device_name == "iosxr_rtr":
        response = result[device_name]
        assert response.failed
        assert isinstance(response.exception, RPCError), response.exception
        assert "<get> operation without filter is not supported" in str(response.exception)
        return
    assert_reply_leaf(result, device_name, *RUNNING_LEAVES[device_name])


def test_get_subtree(nornir, device_name):
    """Read a specific YANG subtree through get."""
    subtree = GET_SUBTREES[device_name]
    result = nornir.filter(name=device_name).run(netconf_get, path=subtree.xml, filter_type="subtree")
    assert_reply_leaf(result, device_name, subtree.leaf, subtree.expected)


def test_get_running_config(nornir, device_name):
    """Read the unfiltered running datastore."""
    result = nornir.filter(name=device_name).run(netconf_get_config, source="running")
    assert_reply_leaf(result, device_name, *RUNNING_LEAVES[device_name])


def test_get_config_subtree(nornir, device_name):
    """Read the configured interface or card through a subtree filter."""
    subtree = CONFIG_SUBTREES[device_name]
    result = nornir.filter(name=device_name).run(
        netconf_get_config, source="running", path=subtree.xml, filter_type="subtree"
    )
    assert_reply_leaf(result, device_name, subtree.leaf, subtree.expected)
