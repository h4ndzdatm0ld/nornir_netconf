"""Test NETCONF schema retrieval on Arista."""

import re
from pathlib import Path

from nornir_netconf.plugins.tasks import netconf_get, netconf_get_schemas
from tests.conftest import xml_dict

DEVICE_NAME = "ceos"

SCHEMA_FILTER = """
<netconf-state xmlns="urn:ietf:params:xml:ns:yang:ietf-netconf-monitoring">
  <schemas/>
</netconf-state>
"""


def test_netconf_get_schema_writes_raw_yang(nornir, tmp_path):
    """Downloaded schemas contain YANG text without the NETCONF wrapper."""
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get, path=SCHEMA_FILTER, filter_type="subtree")
    assert not result.failed, result[DEVICE_NAME].exception
    parsed = xml_dict(result[DEVICE_NAME].result.rpc.data_xml)
    reply = parsed.get("rpc-reply", parsed)
    identifier = reply["data"]["netconf-state"]["schemas"]["schema"][0]["identifier"]

    result = nr.run(
        netconf_get_schemas,
        schemas=[identifier],
        schema_path=str(tmp_path),
    )

    assert not result.failed, result[DEVICE_NAME].exception
    download = result[DEVICE_NAME].result
    assert not download.errors
    assert download.files == [str(tmp_path / f"{identifier}.yang")]
    content = Path(download.files[0]).read_text(encoding="utf-8")
    # A YANG description can mention <rpc-reply>. Check the file boundaries for a wrapper.
    # cEOS can quote the module name even when the advertised identifier is unquoted.
    declaration = re.match(r"""\s*(?:sub)?module\s+(["']?)([\w.-]+)\1\s*\{""", content)
    assert declaration
    assert declaration.group(2) == identifier
    assert content.rstrip().endswith("}")
