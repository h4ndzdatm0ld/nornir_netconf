"""Device-specific YANG payloads and leaves for the shared edit test."""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class ConfigEdit:
    target: str
    template: str
    readback_path: str
    values: Tuple[str, str]


CEOS_BFD = """
<config>
  <bfd xmlns="http://openconfig.net/yang/bfd">
    <config xmlns="http://arista.com/yang/openconfig/bfd/augments">
      <enabled>{value}</enabled>
    </config>
  </bfd>
</config>
"""

IOSXE_DESCRIPTION = """
<config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
  <interfaces xmlns="http://openconfig.net/yang/interfaces">
    <interface>
      <name>GigabitEthernet1</name>
      <config>
        <name>GigabitEthernet1</name>
        <description>{value}</description>
      </config>
    </interface>
  </interfaces>
</config>
"""

IOSXR_CDP = """
<config>
    <cdp xmlns="http://cisco.com/ns/yang/Cisco-IOS-XR-cdp-cfg">
        <timer>{value}</timer>
        <enable>true</enable>
        <log-adjacency></log-adjacency>
        <hold-time>200</hold-time>
        <advertise-v1-only></advertise-v1-only>
    </cdp>
</config>
"""

SROS_VPRN = """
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
                  <address>{value}</address>
                  <prefix-length>32</prefix-length>
              </primary>
          </ipv4>
        </interface>
      </vprn>
    </service>
  </configure>
</config>
"""

SROS_RUNNING_ONLY = """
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

SROS_SERVICE_PATH = ".//{*}configure/{*}service"
SROS_VPRN_PATH = SROS_SERVICE_PATH + "/{*}vprn[{*}service-name='AVIFI']"

CONFIG_EDITS: Dict[str, ConfigEdit] = {
    "ceos": ConfigEdit("candidate", CEOS_BFD, ".//{*}bfd/{*}config/{*}enabled", ("true", "false")),
    "iosxe_rtr": ConfigEdit(
        "running",
        IOSXE_DESCRIPTION,
        ".//{*}interfaces/{*}interface[{*}name='GigabitEthernet1']/{*}description",
        ("NORNIR-NETCONF-DESCRIPTION-1", "NORNIR-NETCONF-DESCRIPTION-2"),
    ),
    "iosxr_rtr": ConfigEdit("candidate", IOSXR_CDP, ".//{*}cdp/{*}timer", ("30", "45")),
    "nokia_rtr": ConfigEdit(
        "candidate",
        SROS_VPRN,
        SROS_VPRN_PATH + "/{*}interface[{*}interface-name='TEST-LOOPBACK']/{*}ipv4/{*}primary/{*}address",
        ("3.3.3.3", "3.3.3.4"),
    ),
}
