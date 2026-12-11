"""Download an advertised YANG schema from each router."""

import re
from pathlib import Path

from nornir_netconf.plugins.tasks import netconf_get, netconf_get_schemas
from tests.integration.replies import reply_data

SCHEMA_FILTER = '<netconf-state xmlns="urn:ietf:params:xml:ns:yang:ietf-netconf-monitoring"><schemas/></netconf-state>'


def test_download_schema(nornir, device_name, tmp_path):
    nr = nornir.filter(name=device_name)
    result = nr.run(netconf_get, path=SCHEMA_FILTER, filter_type="subtree")[device_name]
    assert not result.failed, result.exception
    data = reply_data(result.result.rpc.data_xml)
    identifier = data.findtext("{*}netconf-state/{*}schemas/{*}schema/{*}identifier")
    assert identifier

    result = nr.run(netconf_get_schemas, schemas=[identifier], schema_path=str(tmp_path))[device_name]
    assert not result.failed, result.exception
    download = result.result
    assert not download.errors, download.errors
    assert download.directory == str(tmp_path)
    assert download.files == [str(tmp_path / f"{identifier}.yang")]
    content = Path(download.files[0]).read_text(encoding="utf-8")
    # Modules may start with comments, quote the name, or mention <rpc-reply> inside a description.
    declaration = re.match(
        r"""(?:\s|//[^\n]*(?:\n|$)|/\*.*?\*/)*(?:sub)?module\s+(["']?)([\w.-]+)\1\s*\{""", content, re.S
    )
    assert declaration, f"Missing YANG declaration for {identifier}: {content[:160]!r}"
    assert declaration.group(2) == identifier
