"""NETCONF Schemas."""

from typing import List

from ncclient.operations.rpc import RPCError
from nornir.core.task import Result, Task

from nornir_netconf.plugins.connections import CONNECTION_NAME
from nornir_netconf.plugins.helpers import SchemaResult, YangSchema


def netconf_get_schemas(task: Task, schemas: List[str], schema_path: str) -> Result:  # nosec
    """Fetch provided schemas and write to a file inside of a given directory path, `schema_path`.

    Each schema's raw YANG text will be written to the `schema_path` directory and
    named by the schema identifier.

    The result lists successfully written files and individual download or write errors.

    Args:
        schemas (List[str]): List of schemas to fetch.
        schema_path (str): Directory path to save schemas output.

    Simple Example ::

        > nr.run(task=netconf_get_schemas, schemas=["schema1", "schema2"], schema_path="workdir/schemas")

    Returns:
        Result object with the following attributes set::

          * result (SchemaResult): List of files created, errors, if any and base directory path.
    """
    manager = task.host.get_connection(CONNECTION_NAME, task.nornir.config)
    result = SchemaResult(directory=schema_path)

    for identifier in schemas:
        try:
            YangSchema.validate_identifier(identifier)
            try:
                reply = manager.get_schema(identifier)
            except AttributeError as exc:
                # ncclient can fail while parsing a missing <data> before it returns the reply.
                raise ValueError(f"Could not parse get-schema reply for {identifier!r}: {exc}") from exc
            schema = YangSchema.from_reply(identifier, reply)
            result.files.append(schema.write_to(schema_path))
        except (RPCError, ValueError, OSError) as err_ex:
            result.errors.append(str(err_ex).strip())

    return Result(host=task.host, result=result)
