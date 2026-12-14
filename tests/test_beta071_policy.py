"""Exact, temporary beta exceptions with strict security gates."""

import datetime as dt
import pytest

from test_security067_r2 import G, POLICY, report, run

BETA = "0.7.0-beta.15"

AUTHORIZED = (
    "0.7.0-beta.13",
    "0.7.0-beta.14",
    "0.7.0-beta.15",
)

DENIED = (
    "0.7.0-beta.16",
    "0.7.0-beta.12",
    "0.7.0-beta.2",
    "0.7.0-beta.10",
    "0.7.0-beta.9",
    "0.7.0-beta.99",
    "0.7.0-beta.8",
    "0.6.0-beta.7",
    "0.7.1-beta.1",
    "0.8.0-beta.1",
    "0.7.0-rc.1",
    "0.7.0",
    "1.0.0",
)

@pytest.mark.parametrize("service", ["panel", "agent"])
@pytest.mark.parametrize("arch", ["amd64", "arm64"])
@pytest.mark.parametrize("version", AUTHORIZED)
def test_reviewed_exceptions_for_current_beta(service, arch, version):
    assert set(POLICY["versions"]) == set(AUTHORIZED)
    assert POLICY["expires"] == "2027-01-10"
    assert POLICY["beta_series"] == []
    assert len(POLICY["exceptions"]) == 47

    r = report()
    r["Metadata"]["ImageConfig"]["architecture"] = arch

    r["Results"][0]["Vulnerabilities"] = [
        dict(
            Severity="HIGH",
            VulnerabilityID=e["cve"],
            PkgName=e["package"],
            InstalledVersion=e["version"],
            Status=e["status"],
            DataSource={"ID": "debian"},
        )
        for e in POLICY["exceptions"]
    ]

    def evaluate(v, date):
        return G.evaluate(r, POLICY, service, arch, v, date)

    out = evaluate(version, dt.date(2026, 12, 14))

    assert not out["blocked"]
    assert len(out["temporary_exceptions"]) == 47

    for denied in DENIED:
        assert len(
            evaluate(denied, dt.date(2026, 12, 14))["blocked"]
        ) == 47

    assert len(
        evaluate(version, dt.date(2027, 1, 10))["blocked"]
    ) == 47

    assert len(
        evaluate(version, dt.date(2026, 12, 10))["blocked"]
    ) == 47

    assert len(
        evaluate(version, dt.date(2027, 1, 9))["temporary_exceptions"]
    ) == 47

    assert not any(
        e["cve"] in ("CVE-2026-107494", "CVE-2026-124709")
        for e in POLICY["exceptions"]
    )


@pytest.mark.parametrize("key,value", [
    ("FixedVersion", "99"),
    ("Severity", "CRITICAL"),
    ("InstalledVersion", "99"),
    ("VulnerabilityID", "CVE-unknown"),
    ("PkgName", "unknown-package"),
    ("Status", "unknown"),
    ("DataSource", {"ID": "other"}),
])
def test_new_beta_still_blocks_changed_findings(key, value):
    r = report()
    r["Results"][0]["Vulnerabilities"][0][key] = value

    assert len(
        run(r, version=BETA)["blocked"]
    ) == 1


def test_new_beta_does_not_accept_python_or_caddy():
    r = report()
    r["Results"][0]["Type"] = "python-pkg"

    assert len(run(r, version=BETA)["blocked"]) == 1
    assert len(run(service="caddy", version=BETA)["blocked"]) == 1
    assert len(run(service="pihole", version=BETA)["blocked"]) == 1
