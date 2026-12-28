import os
import time
from datetime import datetime

from dotenv import load_dotenv
from influxdb_client import InfluxDBClient

from scripts.actuator_netmiko import apply_bgp_policy
from scripts.decision_engine import (
    INFLUX_ORG,
    INFLUX_TOKEN,
    INFLUX_URL,
    evaluate_path,
    get_tunnel_metrics,
)

load_dotenv()

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
INET_SLA_ID = "100"
MPLS_SLA_ID = "200"
POLL_INTERVAL = 5


def log(msg):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{now} | {msg}")


def main():
    active_path = "MPLS"
    bad_streak = 0
    good_streak = 0

    log(f"Starting SD-WAN BGP controller (DRY_RUN={DRY_RUN})...")

    with InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG) as client:
        while True:
            try:
                inet = get_tunnel_metrics(client, INET_SLA_ID)
                mpls = get_tunnel_metrics(client, MPLS_SLA_ID)

                action, next_path, bad_streak, good_streak = evaluate_path(
                    mpls, inet, active_path, bad_streak, good_streak
                )

                log(
                    f"INET={inet} | MPLS={mpls} | Action={action} | "
                    f"Active={active_path} | Bad={bad_streak} | Good={good_streak}"
                )

                if action != "HOLD":
                    log(f"[!] SLA breached. Running {action}...")
                    ok = apply_bgp_policy(action, dry_run=DRY_RUN)

                    if ok:
                        active_path = next_path
                        log(f"[+] Done. Active path is now {active_path}.")
                    else:
                        log(f"[-] BGP check failed. Keeping {active_path}.")

            except Exception as err:  # noqa: BLE001
                log(f"[ERR] Loop error: {err}")

            time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
