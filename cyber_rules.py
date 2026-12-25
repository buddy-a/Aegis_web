"""Defensive detection rules for login logs.

Each rule produces a LEAD for a human to review. None of them proves an attack.
Thresholds are simple and visible on purpose, so they are easy to tune.
Only login events are analysed in Phase 6.
"""
from datetime import datetime, timedelta

WINDOW = timedelta(minutes=10)
LONG_WINDOW = timedelta(minutes=60)
FAILURE_THRESHOLD = 5
HIGH_FAILURE_COUNT = 10
MULTI_IP_THRESHOLD = 3
OFF_HOURS_START = 0  # inclusive, UTC
OFF_HOURS_END = 5  # exclusive, UTC

SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}


def _alert(
    rule: str,
    severity: str,
    title: str,
    description: str,
    recommendation: str,
    username: str | None,
    ip_address: str | None,
    events: list[dict],
) -> dict:
    times = [e["occurred_at"] for e in events]
    return {
        "rule": rule,
        "severity": severity,
        "title": title,
        "description": description,
        "recommendation": recommendation,
        "username": username,
        "ip_address": ip_address,
        "count": len(events),
        "first_seen": min(times),
        "last_seen": max(times),
    }


def _bursts(events: list[dict]) -> list[list[dict]]:
    """Groups of at least FAILURE_THRESHOLD events that fall inside one WINDOW."""
    events = sorted(events, key=lambda e: e["occurred_at"])
    groups: list[list[dict]] = []
    i = 0
    while i < len(events):
        j = i
        while j < len(events) and events[j]["occurred_at"] - events[i]["occurred_at"] <= WINDOW:
            j += 1
        if j - i >= FAILURE_THRESHOLD:
            groups.append(events[i:j])
            i = j
        else:
            i += 1
    return groups


def _failed_bursts(records: list[dict]) -> list[dict]:
    failures = [r for r in records if r["outcome"] == "failure"]
    alerts: list[dict] = []

    by_user: dict[str, list[dict]] = {}
    by_ip: dict[str, list[dict]] = {}
    for r in failures:
        by_user.setdefault(r["username"], []).append(r)
        by_ip.setdefault(r["ip_address"], []).append(r)

    for user, events in by_user.items():
        for group in _bursts(events):
            severity = "high" if len(group) >= HIGH_FAILURE_COUNT else "medium"
            alerts.append(_alert(
                "failed_login_burst_user", severity,
                f"Repeated failed logins for {user}",
                f"{len(group)} failed logins for this account within 10 minutes.",
                "Review the account. Confirm the owner knows about it, and check whether "
                "the source IP addresses are expected.",
                user, None, group,
            ))

    for ip, events in by_ip.items():
        for group in _bursts(events):
            severity = "high" if len(group) >= HIGH_FAILURE_COUNT else "medium"
            alerts.append(_alert(
                "failed_login_burst_ip", severity,
                f"Repeated failed logins from {ip}",
                f"{len(group)} failed logins from this IP within 10 minutes, "
                f"across {len({g['username'] for g in group})} account(s).",
                "If the IP is not expected, block or rate-limit it at your firewall or WAF, "
                "and review the other accounts it touched.",
                None, ip, group,
            ))
    return alerts


def _success_after_failures(records: list[dict]) -> list[dict]:
    alerts: list[dict] = []
    failures = [r for r in records if r["outcome"] == "failure"]
    for s in (r for r in records if r["outcome"] == "success"):
        recent = [
            f for f in failures
            if f["username"] == s["username"]
            and timedelta(0) <= s["occurred_at"] - f["occurred_at"] <= WINDOW
        ]
        if len(recent) >= FAILURE_THRESHOLD:
            alerts.append(_alert(
                "success_after_failures", "high",
                f"Successful login for {s['username']} after repeated failures",
                f"{len(recent)} failures for this account in the 10 minutes before a "
                f"successful login from {s['ip_address']}.",
                "Confirm with the account owner that this login was theirs. If not, reset "
                "the password, end active sessions, and enable MFA.",
                s["username"], s["ip_address"], recent + [s],
            ))
    return alerts


def _off_hours(records: list[dict]) -> list[dict]:
    by_user: dict[str, list[dict]] = {}
    for r in records:
        if r["outcome"] != "success":
            continue
        if OFF_HOURS_START <= r["occurred_at"].hour < OFF_HOURS_END:
            by_user.setdefault(r["username"], []).append(r)

    return [
        _alert(
            "off_hours_login", "low",
            f"Off-hours login for {user}",
            f"{len(events)} successful login(s) between {OFF_HOURS_START:02d}:00 and "
            f"{OFF_HOURS_END:02d}:00 UTC.",
            "Check whether this matches the user's normal working hours. If not, verify "
            "with the owner.",
            user, None, events,
        )
        for user, events in by_user.items()
    ]


def _multi_ip(records: list[dict]) -> list[dict]:
    alerts: list[dict] = []
    by_user: dict[str, list[dict]] = {}
    for r in records:
        if r["outcome"] == "success":
            by_user.setdefault(r["username"], []).append(r)

    for user, events in by_user.items():
        events.sort(key=lambda e: e["occurred_at"])
        for i, start in enumerate(events):
            window = [
                e for e in events[i:]
                if e["occurred_at"] - start["occurred_at"] <= LONG_WINDOW
            ]
            ips = {e["ip_address"] for e in window}
            if len(ips) >= MULTI_IP_THRESHOLD:
                alerts.append(_alert(
                    "success_multi_ip", "medium",
                    f"{user} logged in from {len(ips)} IP addresses within an hour",
                    "Successful logins from several networks in a short time.",
                    "Check whether the user really uses these networks, for example a VPN "
                    "or mobile data. If not, reset credentials and review active sessions.",
                    user, None, window,
                ))
                break  # one alert per user is enough
    return alerts


def analyze_logs(records: list[dict]) -> list[dict]:
    """Run every rule. Each record needs: occurred_at (aware datetime), username,
    ip_address, outcome ("success" or "failure"). Returns alerts, most severe first."""
    alerts = (
        _failed_bursts(records)
        + _success_after_failures(records)
        + _off_hours(records)
        + _multi_ip(records)
    )
    alerts.sort(key=lambda a: (SEVERITY_RANK[a["severity"]], -a["last_seen"].timestamp()))
    return alerts
