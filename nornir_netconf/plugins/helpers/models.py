"""Data Models."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Union

from ncclient.manager import Manager
from ncclient.operations.retrieve import GetSchemaReply
from ncclient.operations.rpc import RPCReply
from ncclient.xml_ import NCElement

_MISSING_SCHEMA_TEXT = "NETCONF get-schema reply did not contain schema text."


@dataclass
class RpcResult:
    """RPC Reply Result Model."""

    rpc: Optional[RPCReply] = field(default=None, repr=True)
    manager: Optional[Manager] = field(default=None, repr=False)


@dataclass(frozen=True)
class YangSchema:
    """A single YANG module or submodule, preserving its original source text."""

    identifier: str
    content: str

    def __post_init__(self) -> None:
        self.validate_identifier(self.identifier)
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError(_MISSING_SCHEMA_TEXT)

    @staticmethod
    def validate_identifier(identifier: str) -> None:
        """Reject path components before requesting or writing a schema."""
        if (
            not isinstance(identifier, str)
            or identifier in {"", ".", ".."}
            or any(char in identifier for char in ("/", "\\", ":", "\x00"))
        ):
            raise ValueError(f"Invalid schema identifier: {identifier!r}")

    @classmethod
    def from_reply(cls, identifier: str, reply: Union[GetSchemaReply, NCElement]) -> "YangSchema":
        """Extract the source from a standard or device-transformed ncclient reply."""
        if isinstance(reply, GetSchemaReply):
            try:
                content = reply.data
            except AttributeError as exc:
                # ncclient dereferences the missing <data> element during lazy parsing.
                raise ValueError(_MISSING_SCHEMA_TEXT) from exc
            return cls(identifier, content)

        if isinstance(reply, NCElement):
            for element in reply.xpath("/*[local-name()='rpc-reply']/*[local-name()='data']"):
                if isinstance(element.text, str) and element.text.strip():
                    return cls(identifier, element.text)
            raise ValueError(_MISSING_SCHEMA_TEXT)

        raise ValueError(f"Unsupported get-schema reply type: {type(reply).__name__}")

    def write_to(self, directory: str) -> str:
        """Write the UTF-8 source and return the path of the saved file."""
        path = Path(directory) / f"{self.identifier}.yang"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.content.encode("utf-8"))
        return str(path)


@dataclass
class SchemaResult:
    """Get Schema Result."""

    directory: str = field(repr=True)
    errors: List[str] = field(repr=False, default_factory=list)
    files: List[str] = field(repr=False, default_factory=list)
