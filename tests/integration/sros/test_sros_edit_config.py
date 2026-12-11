"""Integration Testing Deploying L3VPN via Netconf to candidate datastore and committing."""

import os

from nornir_netconf.plugins.tasks import (
    netconf_commit,
    netconf_edit_config,
    netconf_get_config,
    netconf_validate,
)
from tests.conftest import CONFIGS_DIR, skip_integration_tests, xml_dict

DEVICE_NAME = "nokia_rtr"

RUNNING_ONLY = """
<config>
  <configure xmlns="urn:nokia.com:sros:ns:yang:sr:conf">
    <system>
      <management-interface>
        <netconf>
          <auto-config-save>false</auto-config-save>
        </netconf>
      </management-interface>
    </system>
  </configure>
</config>
"""

DEPLOY_SERVICE = """
<config>
  <configure xmlns="urn:nokia.com:sros:ns:yang:sr:conf">
    <service>
      <customer>
        <customer-name>AVIFI-CO</customer-name>
        <customer-id>200</customer-id>
      </customer>
      <vprn>
        <service-name>AVIFI</service-name>
        <service-id>100</service-id>
        <admin-state>enable</admin-state>
        <customer>AVIFI-CO</customer>
        <autonomous-system>64500</autonomous-system>
        <vprn-type>regular</vprn-type>
        <bgp-ipvpn>
          <mpls>
            <admin-state>enable</admin-state>
            <route-distinguisher>64500:100</route-distinguisher>
            <vrf-target>
              <community>target:64500:100</community>
            </vrf-target>
            <auto-bind-tunnel>
              <resolution>any</resolution>
            </auto-bind-tunnel>
          </mpls>
        </bgp-ipvpn>
        <interface>
          <interface-name>TEST-LOOPBACK</interface-name>
          <loopback>true</loopback>
          <ipv4>
              <primary>
                  <address>3.3.3.3</address>
                  <prefix-length>32</prefix-length>
              </primary>
          </ipv4>
        </interface>
      </vprn>
    </service>
  </configure>
</config>
"""


@skip_integration_tests
def test_sros_netconf_edit_config_service(nornir):
    """Test NETCONF edit-config."""
    nr = nornir.filter(name=DEVICE_NAME)
    if os.environ.get("SROS_EPHEMERAL_LAB") == "1":
        # The disposable vr-sros guest has no reliable TFTP startup store.
        # Stage this with the service so commit still has to update running.
        result = nr.run(netconf_edit_config, target="candidate", config=RUNNING_ONLY)
        assert not result[DEVICE_NAME].failed, result[DEVICE_NAME].exception
    # Edit Candidate Config
    result = nr.run(task=netconf_edit_config, target="candidate", config=DEPLOY_SERVICE)
    assert not result[DEVICE_NAME].failed, result[DEVICE_NAME].exception
    validate = nr.run(task=netconf_validate)
    assert not validate[DEVICE_NAME].failed, validate[DEVICE_NAME].exception
    # Commit Config into `Running` datastore
    result = nr.run(netconf_commit)
    assert not result[DEVICE_NAME].failed, result[DEVICE_NAME].exception
    # Grab Full Config from datastore
    result = nr.run(
        netconf_get_config,
        source="running",
    )
    assert not result[DEVICE_NAME].failed, result[DEVICE_NAME].exception
    with open(f"{CONFIGS_DIR}/{DEVICE_NAME}-full-config-post.xml", "w+") as file:
        file.write(result[DEVICE_NAME].result.rpc.data_xml)
    parsed = xml_dict(result[DEVICE_NAME].result.rpc.data_xml)
    service = parsed["rpc-reply"]["data"]["configure"]["service"]
    assert service["customer"]["customer-name"] == "AVIFI-CO"
    assert service["vprn"]["service-name"] == "AVIFI"
    assert service["vprn"]["interface"]["ipv4"]["primary"]["address"] == "3.3.3.3"
