"""Read the NETCONF data element from standard and device-transformed replies."""

import re

from ncclient.xml_ import BASE_NS_1_0, NCElement, to_ele


def reply_data(xml: str):
    root = to_ele(xml)
    if root.tag in ("data", f"{{{BASE_NS_1_0}}}data"):
        return root
    assert root.tag in ("rpc-reply", f"{{{BASE_NS_1_0}}}rpc-reply"), root.tag
    data = root.find("{*}data")
    assert data is not None, "Missing NETCONF data in rpc-reply"
    return data


def assert_ok(reply):
    """Require an acknowledged RPC for both reply types returned by ncclient."""
    if isinstance(reply, NCElement):
        assert reply.xpath("/*[local-name()='rpc-reply']/*[local-name()='ok']"), reply.data_xml
    else:
        assert reply.ok, reply.xml


def yang_module_name(content):
    """Read a YANG declaration after any leading whitespace and comments."""
    pos = 0
    while pos < len(content):
        if content[pos].isspace():
            pos += 1
        elif content.startswith("//", pos):
            end = content.find("\n", pos + 2)
            if end == -1:
                return None
            pos = end + 1
        elif content.startswith("/*", pos):
            end = content.find("*/", pos + 2)
            if end == -1:
                return None
            pos = end + 2
        else:
            break
    match = re.match(r"""(?:sub)?module\s+(["']?)([\w.-]+)\1\s*\{""", content[pos:])
    return match.group(2) if match else None
