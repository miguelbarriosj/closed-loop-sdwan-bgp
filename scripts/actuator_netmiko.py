import os

from dotenv import load_dotenv
from netmiko import (
    ConnectHandler,
    NetmikoAuthenticationException,
    NetmikoTimeoutException,
)

load_dotenv()

EDGE_ROUTER = {
    "device_type": "cisco_ios",
    "host": os.environ["EDGE_ROUTER_IP"],
    "username": os.environ["ROUTER_USER"],
    "password": os.environ["ROUTER_PASS"],
}

INET_PEER = os.getenv("INET_PEER_IP", "172.16.1.1")
MPLS_PEER = os.getenv("MPLS_PEER_IP", "172.16.2.1")


def build_bgp_commands(action):
    """Build reference BGP policy commands (production route-maps omitted)."""
    if action == "SWITCH_TO_INET":
        return [
            "route-map POLICY_INET_PRIMARY permit 10",
            "description Reference traffic shift to INET",
        ]

    if action == "SWITCH_TO_MPLS":
        return [
            "route-map POLICY_MPLS_PRIMARY permit 10",
            "description Reference traffic shift to MPLS",
        ]

    return []


def apply_bgp_policy(action, dry_run=False):
    cmds = build_bgp_commands(action)
    if not cmds:
        return True

    if dry_run:
        print(f"[DRY-RUN] Pushing {action} to {EDGE_ROUTER['host']}: {cmds}")
        return True

    try:
        with ConnectHandler(**EDGE_ROUTER) as net_connect:
            net_connect.send_config_set(cmds)
            bgp_summary = net_connect.send_command("show ip bgp summary")
    except (NetmikoTimeoutException, NetmikoAuthenticationException, OSError) as err:
        print(f"[ERR] SSH failed on {EDGE_ROUTER['host']}: {err}")
        return False

    # Verify peers remain established
    for line in bgp_summary.splitlines():
        if (INET_PEER in line or MPLS_PEER in line) and ("Idle" in line or "Active" in line):
            return False

    return INET_PEER in bgp_summary and MPLS_PEER in bgp_summary
