# Closed-Loop SD-WAN BGP Traffic Engineering

![CI Pipeline](https://github.com/miguelbarriosj/closed-loop-sdwan-bgp/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Ansible](https://img.shields.io/badge/Ansible-Cisco_IOS-red)
![Cisco IOS-XE](https://img.shields.io/badge/Cisco-IOS--XE_%2F_IOL-049fd9)

An automated **Closed-Loop Traffic Engineering** controller built for multi-homed WAN environments. It streams real-time SLA metrics via **Model-Driven Telemetry (`YANG-Push` over `gRPC`)** from a Cisco IOS-XE edge node (`CSR1000v`) into `Telegraf` and `InfluxDB v2`, dynamically steering branch traffic between **MPLS** and **Internet (INET)** GRE/IPsec overlay transports using **iBGP path attributes** (`Local-Preference` and `MED`).

---

## Topology & Architecture

![Architecture Diagram](docs/architecture.png)

### Lab Environment & Platforms
* **Primary Telemetry Edge (`branch-01`):** Cisco CSR1000v (`IOS-XE 17.3`) running IP SLA UDP-Jitter probes and `YANG-Push` gRPC dial-out subscriptions.
* **Core Gateway & Transit Nodes (`core-gw`, `branch-02`, `ISP`, `MPLS`):** Cisco IOS on Linux (`IOL`) emulating dual-transport WAN underlay and iBGP Route-Reflector topology.
* **Control Plane Server (`192.168.10.251`):** Dockerized Ubuntu 24.04 environment hosting `Telegraf`, `InfluxDB v2`, `Ansible`, and the Python controller.

---

## How It Works

1. **Day-0 Infrastructure Provisioning (`ansible/`):**
   * Renders and pushes underlay interfaces, GRE/IPsec encrypted tunnels with BFD (`overlay_tunnels.j2`), and iBGP route-reflector peerings with route-maps (`bgp.j2`) across all routers.
2. **Model-Driven Telemetry (`telemetry/`):**
   * `branch-01` executes IP SLA `100` (INET) and `200` (MPLS) UDP-Jitter probes every 10s and streams `/ip-sla-ios-xe-oper:ip-sla-stats/sla-oper-entry` every 5s via `gRPC` (`kvgpb`) to `Telegraf` and `InfluxDB v2`.
3. **Hysteresis Decision Engine (`scripts/decision_engine.py`):**
   * **SLA Thresholds:** `RTT > 100.0 ms` or `Packet Loss > 2.0%`.
   * **Failover:** Steers traffic to INET (`SWITCH_TO_INET`) after **3 consecutive MPLS breaches** (15s), provided INET meets SLA.
   * **Dual-Degradation Guard:** Holds current routing state if both transports fail simultaneously.
   * **Failback:** Restores MPLS primary routing (`SWITCH_TO_MPLS`) after **5 consecutive healthy MPLS samples** (25s).
4. **Zero-Drop BGP Actuation (`scripts/actuator_netmiko.py`):**
   * Updates `IN_*_PREFERENCE` (`Local-Preference`) and `OUT_*_MED` (`MED`) via Netmiko SSH, triggers `clear ip bgp ... soft` to avoid session flaps, and validates peer health via `show ip bgp summary`.
5. **Automated CI Pipeline (`tests/`, `.github/workflows/ci.yml`):**
   * Enforces `ruff` code linting and `pytest` unit/mocked-SSH test suites on every push and pull request.

---

## Quick Start

### 1. Environment Setup
```bash
cp .env.example .env
# Update .env with management IPs, SSH credentials, and InfluxDB token
```

### 2. Run Linter & Unit Tests
```bash
ruff check scripts/ tests/
pytest -v --cov=scripts
```

### 3. Start the Closed-Loop Controller
```bash
# Set DRY_RUN=false in .env to push live route-map updates
python3 -m scripts.sdwan_controller
```

---

## Sample Controller Output

```text
2026-12-10 10:15:00 | Starting SD-WAN BGP controller (DRY_RUN=false)...
2026-12-10 10:15:05 | INET={'rtt': 28.4, 'loss': 0.0} | MPLS={'rtt': 142.1, 'loss': 0.0} | Action=HOLD | Active=MPLS | Bad=1 | Good=0
2026-12-10 10:15:10 | INET={'rtt': 29.0, 'loss': 0.0} | MPLS={'rtt': 155.3, 'loss': 4.0} | Action=HOLD | Active=MPLS | Bad=2 | Good=0
2026-12-10 10:15:15 | INET={'rtt': 27.8, 'loss': 0.0} | MPLS={'rtt': 160.0, 'loss': 5.0} | Action=SWITCH_TO_INET | Active=MPLS | Bad=0 | Good=0
2026-12-10 10:15:15 | [!] SLA breached. Running SWITCH_TO_INET...
2026-12-10 10:15:17 | [+] Done. Active path is now INET.
```
