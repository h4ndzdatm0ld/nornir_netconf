"""Wait for the local Containerlab routers to finish booting before integration tests."""

import json
import logging
import os
import sys
import time

from nornir import InitNornir
from nornir.core.filter import F

from nornir_netconf.plugins.tasks import netconf_capabilities

PROBE_TIMEOUT = 15
CONTAINERS = {
    "ceos": "clab-arista-testing-ceos",
    "iosxe_rtr": "clab-netconf-testing-vr-csr-1",
    "iosxr_rtr": "clab-netconf-testing-xrv-p1",
    "nokia_rtr": "clab-netconf-testing-sros-p2",
}


def lab_devices():
    """Only omit XRv when CI exhausts its Intel runner allocations."""
    if os.environ.get("NETCONF_SKIP_XR") == "1":
        return tuple(name for name in CONTAINERS if name != "iosxr_rtr")
    return tuple(CONTAINERS)


def main():
    """Check Docker's address assignments before connecting to any inventory host."""
    addresses = {
        node["Name"]: node["IPv4Address"].split("/")[0]
        for network in json.load(sys.stdin)
        for node in network["Containers"].values()
    }
    nr = InitNornir(
        inventory={
            "plugin": "SimpleInventory",
            "options": {
                "host_file": "tests/inventory_data/hosts.yml",
                "group_file": "tests/inventory_data/groups.yml",
            },
        },
        logging={"enabled": False},
    ).filter(F(groups__contains="integration"))
    if set(nr.inventory.hosts) != set(CONTAINERS):
        sys.exit("The integration inventory does not match the expected lab devices.")
    pending = set(lab_devices())
    for name in pending:
        host = nr.inventory.hosts[name]
        options = host.get_connection_parameters("netconf")
        if not options.hostname or addresses.get(CONTAINERS[name]) != options.hostname:
            sys.exit(f"Refusing to contact {name}: its local container does not own {options.hostname}.")
        # Keep boot probes short without changing the timeouts for the test suite.
        options.extras = {**(options.extras or {}), "timeout": PROBE_TIMEOUT}
        host.connection_options["netconf"] = options

    # A vrnetlab port forward can accept TCP long before the guest supports NETCONF.
    deadline = time.monotonic() + 12 * 60
    while pending:
        print("Checking NETCONF on", ", ".join(sorted(pending)))
        targets = nr.filter(filter_func=lambda host: host.name in pending)
        try:
            results = targets.run(task=netconf_capabilities, on_failed=True)
            for name, result in results.items():
                if not result.failed and result.result.rpc:
                    print(f"{name}: NETCONF ready")
                    pending.remove(name)
                elif result.failed:
                    print(f"{name}: {type(result.exception).__name__}")
        finally:
            targets.close_connections(on_failed=True)
        if pending:
            if time.monotonic() >= deadline:
                sys.exit("NETCONF readiness timed out on " + ", ".join(sorted(pending)))
            time.sleep(15)


if __name__ == "__main__":
    # Suppress connection tracebacks while the guests are still starting.
    logging.disable(logging.ERROR)
    main()
