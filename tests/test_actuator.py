import os
from unittest.mock import MagicMock, patch

from netmiko import NetmikoTimeoutException

os.environ.setdefault("EDGE_ROUTER_IP", "192.0.2.1")
os.environ.setdefault("ROUTER_USER", "netops")
os.environ.setdefault("ROUTER_PASS", "dummy_pass")

from scripts.actuator_netmiko import apply_bgp_policy, build_bgp_commands  # noqa: E402

BGP_OK = """
Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
172.16.1.1      4        65510     120     125       12    0    0 00:45:10        4
172.16.2.1      4        65510     118     122       12    0    0 00:45:08        4
"""

BGP_DOWN = """
Neighbor        V           AS MsgRcvd MsgSent   TblVer  InQ OutQ Up/Down  State/PfxRcd
172.16.1.1      4        65510     120     125       12    0    0 00:00:05 Active
172.16.2.1      4        65510     118     122       12    0    0 00:45:08        4
"""


def test_commands_switch_to_inet():
    cmds = build_bgp_commands("SWITCH_TO_INET")
    assert "route-map POLICY_INET_PRIMARY permit 10" in cmds


def test_commands_switch_to_mpls():
    cmds = build_bgp_commands("SWITCH_TO_MPLS")
    assert "route-map POLICY_MPLS_PRIMARY permit 10" in cmds


def test_unknown_action_returns_empty():
    assert build_bgp_commands("HOLD") == []


@patch("scripts.actuator_netmiko.ConnectHandler")
def test_dry_run_does_not_connect(mock_ssh):
    assert apply_bgp_policy("SWITCH_TO_INET", dry_run=True) is True
    mock_ssh.assert_not_called()


@patch("scripts.actuator_netmiko.ConnectHandler")
def test_apply_policy_success(mock_ssh):
    conn = MagicMock()
    mock_ssh.return_value.__enter__.return_value = conn
    conn.send_command.return_value = BGP_OK

    assert apply_bgp_policy("SWITCH_TO_INET", dry_run=False) is True
    conn.send_config_set.assert_called_once()


@patch("scripts.actuator_netmiko.ConnectHandler")
def test_apply_policy_detects_down_neighbor(mock_ssh):
    conn = MagicMock()
    mock_ssh.return_value.__enter__.return_value = conn
    conn.send_command.return_value = BGP_DOWN

    assert apply_bgp_policy("SWITCH_TO_INET", dry_run=False) is False


@patch("scripts.actuator_netmiko.ConnectHandler")
def test_apply_policy_handles_ssh_timeout(mock_ssh):
    mock_ssh.side_effect = NetmikoTimeoutException("Timeout")
    assert apply_bgp_policy("SWITCH_TO_INET", dry_run=False) is False
