"""Verify NETCONF session capabilities on each lab platform."""

from ncclient.capabilities import Capabilities

from nornir_netconf.plugins.helpers import RpcResult
from nornir_netconf.plugins.tasks import netconf_capabilities

CAPABILITIES = {
    "ceos": "http://openconfig.net/yang/policy-forwarding?module=openconfig-policy-forwarding&revision=2021-08-06",
    "iosxe_rtr": "http://cisco.com/ns/yang/Cisco-IOS-XE-device-tracking?module=Cisco-IOS-XE-device-tracking&revision=2020-03-01",
    "iosxr_rtr": "http://cisco.com/ns/yang/Cisco-IOS-XR-es-acl-datatypes?module=Cisco-IOS-XR-es-acl-datatypes&revision=2015-11-09",
    "nokia_rtr": "urn:nokia.com:sros:ns:yang:sr:types-rsvp?module=nokia-types-rsvp&revision=2018-02-08",
}


def test_netconf_capabilities(nornir, device_name):
    response = nornir.filter(name=device_name).run(netconf_capabilities)[device_name]
    assert not response.failed, response.exception
    assert isinstance(response.result, RpcResult)
    assert isinstance(response.result.rpc, Capabilities)
    assert CAPABILITIES[device_name] in response.result.rpc
