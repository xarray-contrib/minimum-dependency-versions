import datetime as dt
import textwrap
from io import StringIO

import pytest
from rattler import Version

from minimum_versions.policy import Policy, parse_policy
from minimum_versions.release import Release


@pytest.mark.parametrize(
    ["package_name", "policy", "today", "expected"],
    (
        (
            "numpy",
            Policy({"numpy": 6}, 12, {}),
            dt.date(2023, 12, 12),
            Release(Version("1.23.0"), 0, dt.datetime(2023, 6, 9)),
        ),
        (
            "scipy",
            Policy({"numpy": 6}, 8, {}),
            dt.date(2024, 9, 5),
            Release(Version("1.2.0"), 0, dt.datetime(2024, 1, 3)),
        ),
        (
            "scipy",
            Policy({"numpy": 6}, 8, overrides={"scipy": Version("1.1.1")}),
            dt.date(2024, 9, 5),
            Release(Version("1.1.1"), 0, dt.datetime(2023, 12, 1)),
        ),
        pytest.param(
            "netcdf4",
            Policy({}, 12, {}),
            dt.date(2025, 9, 1),
            Release(Version("1.7.1"), 0, dt.datetime(2024, 6, 18)),
            id="no-x.y.0-release",
        ),
        pytest.param(
            "netcdf4",
            Policy({}, 12, {}),
            dt.date(2024, 9, 1),
            Release(Version("1.6.0"), 0, dt.datetime(2022, 6, 29)),
            id="no-x.y.0-release-too-recent",
        ),
        pytest.param(
            "pandas",
            Policy({}, 12, {}),
            dt.date(2024, 9, 1),
            Release(Version("2.3.0post0"), 0, dt.datetime(2022, 6, 29)),
            id="post_release",
        ),
    ),
)
def test_policy_minimum_version(package_name, policy, today, expected):
    releases = {
        "numpy": [
            Release(Version("1.22.0"), 0, dt.datetime(2022, 12, 1)),
            Release(Version("1.22.1"), 0, dt.datetime(2023, 2, 5)),
            Release(Version("1.23.0"), 0, dt.datetime(2023, 6, 9)),
            Release(Version("1.23.1"), 0, dt.datetime(2023, 8, 12)),
            Release(Version("1.23.2"), 0, dt.datetime(2023, 12, 5)),
        ],
        "scipy": [
            Release(Version("1.0.0"), 0, dt.datetime(2022, 11, 10)),
            Release(Version("1.0.1"), 0, dt.datetime(2023, 1, 13)),
            Release(Version("1.1.0"), 0, dt.datetime(2023, 9, 21)),
            Release(Version("1.1.1"), 0, dt.datetime(2023, 12, 1)),
            Release(Version("1.2.0"), 0, dt.datetime(2024, 1, 3)),
            Release(Version("1.2.1"), 0, dt.datetime(2024, 2, 5)),
        ],
        "netcdf4": [
            Release(Version("1.6.0"), 0, dt.datetime(2022, 6, 29)),
            Release(Version("1.6.5"), 0, dt.datetime(2023, 10, 20)),
            Release(Version("1.7.0rc1"), 0, dt.datetime(2024, 5, 1)),
            Release(Version("1.7.1"), 0, dt.datetime(2024, 6, 18)),
            Release(Version("1.7.2"), 0, dt.datetime(2024, 10, 22)),
        ],
        "pandas": [
            Release(Version("2.3.0post0"), 0, dt.datetime(2022, 6, 29)),
            Release(Version("2.3.1"), 0, dt.datetime(2023, 10, 20)),
        ],
    }

    actual = policy.minimum_version(today, package_name, releases[package_name])

    assert actual == expected


@pytest.mark.parametrize(
    ["content", "expected"],
    (
        pytest.param(
            """\
            channels: [conda-forge]
            platforms: [noarch]
            policy:
              packages:
                numpy: 12
              default: 6
              overrides: {}
              exclude: []
              ignored_violations: []
            """,
            Policy(
                {"numpy": 12},
                6,
                overrides={},
                channels=["conda-forge"],
                platforms=["noarch"],
            ),
            id="normal",
        ),
        pytest.param(
            """\
            channels: [conda-forge]
            platforms: [noarch]
            policy:
              packages:
                numpy: 12
              default: 6
              overrides:
                scipy: "1.2.1"
              exclude: []
              ignored_violations: []
            """,
            Policy(
                {"numpy": 12},
                6,
                overrides={"scipy": Version("1.2.1")},
                channels=["conda-forge"],
                platforms=["noarch"],
            ),
            id="overrides",
        ),
    ),
)
def test_parse_policy(content, expected):
    f = StringIO(textwrap.dedent(content.rstrip()))
    actual = parse_policy(f)
    assert actual == expected
