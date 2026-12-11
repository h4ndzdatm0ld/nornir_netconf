"""Test NETCONF get schemas unit test."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from ncclient.operations.retrieve import GetSchemaReply
from ncclient.operations.rpc import RPCError, RPCReply, to_ele
from ncclient.xml_ import NCElement

from nornir_netconf.plugins.helpers import YangSchema
from nornir_netconf.plugins.tasks import netconf_get_schemas

DEVICE_NAME = "nokia_rtr"

YANG_SCHEMA = """module example {
  namespace "urn:example";
  prefix example;
}
"""

WRAPPED_SCHEMA = f"""<?xml version="1.0" encoding="UTF-8"?>
<rpc-reply xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
  <data xmlns="urn:ietf:params:xml:ns:yang:ietf-netconf-monitoring"><![CDATA[{YANG_SCHEMA}]]></data>
</rpc-reply>
"""


xml_resp = """
<rpc-reply message-id="urn:uuid:15ceca00-904e-11e4-94ad-5c514f91ab3f">
    <load-configuration-results>
        <rpc-error>
            <error-severity>error</error-severity>
            <error-info>
                <bad-element>system1</bad-element>
            </error-info>
            <error-message>syntax error</error-message>
        </rpc-error>
        <rpc-error>
            <error-severity>error</error-severity>
            <error-info>
                <bad-element>}</bad-element>
            </error-info>
            <error-message>error recovery ignores input until this point</error-message>
        </rpc-error>
    </load-configuration-results>
</rpc-reply>
"""


def test_schema_content_uses_parsed_data():
    """Use ncclient's parser with an XML declaration and CDATA wrapper."""
    schema = YangSchema.from_reply("example", GetSchemaReply(WRAPPED_SCHEMA))
    assert schema == YangSchema(identifier="example", content=YANG_SCHEMA)


def test_schema_content_uses_parsed_xml_element():
    """Use ncclient's parsed XML API when a device handler returns NCElement."""
    reply = GetSchemaReply(WRAPPED_SCHEMA)
    reply.parse()
    schema_reply = NCElement(reply, lambda root: root)

    assert YangSchema.from_reply("example", schema_reply).content == YANG_SCHEMA


def test_schema_content_rejects_nested_error_data():
    """A data element inside error details is not a schema payload."""
    reply = RPCReply("<rpc-reply><rpc-error><error-info><data>diagnostic</data></error-info></rpc-error></rpc-reply>")
    reply.parse()
    with pytest.raises(ValueError, match="did not contain schema text"):
        YangSchema.from_reply("example", NCElement(reply, lambda root: root))


def test_schema_content_skips_empty_parsed_xml_elements():
    """Ignore empty data elements before accepting schema text."""
    reply = RPCReply(f"<rpc-reply><data/><data>{YANG_SCHEMA}</data></rpc-reply>")
    reply.parse()
    schema_reply = NCElement(reply, lambda root: root)

    assert YangSchema.from_reply("example", schema_reply).content == YANG_SCHEMA


@pytest.mark.parametrize(
    "schema", [None, "", ".", "..", "../example", "/tmp/example", r"..\example", "D:example", "bad\x00name"]
)
def test_schema_filename_rejects_unsafe_identifiers(schema):
    """Schema identifiers cannot write outside the requested directory."""
    with pytest.raises(ValueError, match="Invalid schema identifier"):
        YangSchema(identifier=schema, content=YANG_SCHEMA)


@pytest.mark.parametrize("payload", ["", "  \n ", None])
def test_schema_content_rejects_missing_data(payload):
    """An empty or missing data element is not a downloaded schema."""
    xml = WRAPPED_SCHEMA.replace(YANG_SCHEMA, payload) if payload is not None else "<rpc-reply/>"
    with pytest.raises(ValueError, match="did not contain schema text"):
        YangSchema.from_reply("example", GetSchemaReply(xml))


def test_schema_rejects_unrelated_reply():
    """An unrelated RPC cannot provide the schema, even if it has a data attribute."""
    with pytest.raises(ValueError, match="Unsupported get-schema reply type"):
        YangSchema.from_reply("example", MagicMock(data=YANG_SCHEMA))


def test_schema_write_preserves_source(tmp_path):
    """Creating nested directories must preserve source whitespace and Unicode."""
    source = "\n// café\n" + YANG_SCHEMA + "\n"
    schema = YangSchema(identifier="example", content=source)
    path = schema.write_to(str(tmp_path / "nested" / "schemas"))
    assert Path(path) == tmp_path / "nested" / "schemas" / "example.yang"
    assert Path(path).read_bytes() == source.encode("utf-8")


@patch("ncclient.manager.connect_ssh")
def test_schema_write_failure_continues_batch(ssh, nornir, tmp_path):
    """Record only files successfully written, even when a destination is occupied."""
    (tmp_path / "blocked.yang").mkdir()
    ssh.return_value.get_schema.return_value = GetSchemaReply(WRAPPED_SCHEMA)
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["blocked", "example"], schema_path=str(tmp_path))
    download = result[DEVICE_NAME].result
    assert not result.failed
    assert download.files == [str(tmp_path / "example.yang")]
    assert len(download.errors) == 1
    assert "blocked.yang" in download.errors[0]


@patch("ncclient.manager.connect_ssh")
def test_schema_eager_parse_failure_continues_batch(ssh, nornir, tmp_path):
    """Synchronous ncclient parses each reply before returning it to the task."""

    def get_schema(identifier):
        reply = GetSchemaReply("<rpc-reply/>" if identifier == "missing" else WRAPPED_SCHEMA)
        reply.parse()
        return reply

    ssh.return_value.get_schema.side_effect = get_schema
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["missing", "example"], schema_path=str(tmp_path))
    download = result[DEVICE_NAME].result
    assert not result.failed
    assert download.files == [str(tmp_path / "example.yang")]
    assert len(download.errors) == 1
    assert "missing" in download.errors[0]
    assert not (tmp_path / "missing.yang").exists()


@patch("ncclient.manager.connect_ssh")
def test_netconf_get_schema_schema_path(ssh, nornir, tmp_path):
    """Test NETCONF Capabilities + Get Schemas success."""
    ssh.return_value.get_schema.return_value = GetSchemaReply(WRAPPED_SCHEMA)
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["nokia-conf-aaa"], schema_path=str(tmp_path))
    assert not result[DEVICE_NAME].failed
    assert result[DEVICE_NAME].result.files[0] == f"{tmp_path}/nokia-conf-aaa.yang"


@pytest.mark.parametrize(
    "source",
    [YANG_SCHEMA, YANG_SCHEMA.replace("}", '  description "The <rpc-reply> element contains the result.";\n}')],
    ids=["simple", "rpc-reply-in-description"],
)
@patch("ncclient.manager.connect_ssh")
def test_netconf_get_schema_writes_raw_yang(ssh, source, nornir, tmp_path):
    """Remove the NETCONF wrapper while preserving the entire YANG source."""
    ssh.return_value.get_schema.return_value = GetSchemaReply(WRAPPED_SCHEMA.replace(YANG_SCHEMA, source))
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["example"], schema_path=str(tmp_path))

    schema_file = Path(result[DEVICE_NAME].result.files[0])
    content = schema_file.read_text(encoding="utf-8")
    assert result[DEVICE_NAME].result.directory == str(tmp_path)
    assert content == source


@patch("ncclient.manager.connect_ssh")
def test_netconf_get_schema_rejects_path_traversal(ssh, nornir, tmp_path):
    """A schema identifier cannot write outside schema_path."""
    ssh.return_value.get_schema.return_value = GetSchemaReply(WRAPPED_SCHEMA)
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["../example"], schema_path=str(tmp_path))

    assert result[DEVICE_NAME].result.files == []
    assert result[DEVICE_NAME].result.errors == ["Invalid schema identifier: '../example'"]
    assert not (tmp_path.parent / "example.yang").exists()
    ssh.return_value.get_schema.assert_not_called()


@patch("ncclient.manager.connect_ssh")
def test_netconf_get_schema_rejects_missing_data(ssh, nornir, tmp_path):
    """Skip the empty reply and continue the batch without losing XML-escaped text."""
    escaped = WRAPPED_SCHEMA.replace(f"<![CDATA[{YANG_SCHEMA}]]>", 'module valid { description "a &amp; b &lt; c"; }')
    ssh.return_value.get_schema.side_effect = [
        GetSchemaReply(WRAPPED_SCHEMA.replace(YANG_SCHEMA, " ")),
        GetSchemaReply(escaped),
    ]
    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(netconf_get_schemas, schemas=["example", "valid"], schema_path=str(tmp_path))

    assert not result.failed
    assert result[DEVICE_NAME].result.files == [str(tmp_path / "valid.yang")]
    assert (tmp_path / "valid.yang").read_text(encoding="utf-8") == 'module valid { description "a & b < c"; }'
    assert result[DEVICE_NAME].result.errors == ["NETCONF get-schema reply did not contain schema text."]
    assert not (tmp_path / "example.yang").exists()


@patch("ncclient.manager.connect_ssh")
def test_netconf_get_schema_exception(ssh, nornir):
    """Test NETCONF Capabilities + Get Schemas failure, exception."""
    response = MagicMock()
    response.get_schema.side_effect = RPCError(to_ele(xml_resp))
    # Assign the side_effect to trigger on get_schema call and hit exception.
    ssh.side_effect = [response]

    nr = nornir.filter(name=DEVICE_NAME)
    result = nr.run(
        netconf_get_schemas, schemas=["nokia-conf-aaa", "some-other"], schema_path="tests/test_data/schema_path"
    )
    expected_results = 2
    assert len(result[DEVICE_NAME].result.errors) == expected_results
