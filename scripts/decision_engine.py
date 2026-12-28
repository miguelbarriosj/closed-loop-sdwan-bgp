import os

from dotenv import load_dotenv

load_dotenv()

INFLUX_URL = os.getenv("INFLUX_URL", "http://localhost:8086")
INFLUX_TOKEN = os.getenv("INFLUX_TOKEN", "")
INFLUX_ORG = os.getenv("INFLUX_ORG", "netdevops")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET", "sdwan_telemetry")

MAX_RTT_MS = 100.0
MAX_LOSS_PCT = 2.0


def get_tunnel_metrics(client, oper_id):
    query = f'''
    from(bucket: "{INFLUX_BUCKET}")
      |> range(start: -5m)
      |> filter(fn: (r) => r._measurement == "ip_sla_stats")
      |> filter(fn: (r) => r.oper_id == "{oper_id}")
      |> last()
    '''
    tables = client.query_api().query(query, org=INFLUX_ORG)

    raw_data = {}
    for table in tables:
        for record in table.records:
            raw_data[record.get_field()] = record.get_value()

    if not raw_data:
        return None

    rtt = raw_data.get("rtt_info/latest_rtt/rtt", 0)
    total_packets = raw_data.get("stats/rtt/rtt_count", 1) or 1
    lost_packets = (
        raw_data.get("stats/packet_loss/sd_loss/loss_count", 0)
        + raw_data.get("stats/packet_loss/ds_loss/loss_count", 0)
    )
    loss_pct = round((lost_packets / total_packets) * 100, 2)

    return {"rtt": rtt, "loss": loss_pct}


def evaluate_path(mpls, inet, current_path, bad_streak, good_streak):
    if not mpls or not inet:
        return "HOLD", current_path, bad_streak, good_streak

    mpls_bad = (mpls["rtt"] > MAX_RTT_MS) or (mpls["loss"] > MAX_LOSS_PCT)
    inet_bad = (inet["rtt"] > MAX_RTT_MS) or (inet["loss"] > MAX_LOSS_PCT)

    if mpls_bad:
        bad_streak += 1
        good_streak = 0
    else:
        good_streak += 1
        bad_streak = 0

    # Failover after 3 bad samples
    if current_path == "MPLS" and bad_streak >= 3 and not inet_bad:
        return "SWITCH_TO_INET", "INET", 0, 0

    # Failback after 5 good samples
    if current_path == "INET" and good_streak >= 5:
        return "SWITCH_TO_MPLS", "MPLS", 0, 0

    return "HOLD", current_path, bad_streak, good_streak
