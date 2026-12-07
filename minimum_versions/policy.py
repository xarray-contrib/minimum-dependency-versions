import bisect
from dataclasses import dataclass, field

import jsonschema
import yaml
from dateutil.relativedelta import relativedelta
from rattler import Version
from tlz.dicttoolz import valmap
from tlz.itertoolz import groupby

schema = {
    "type": "object",
    "properties": {
        "channels": {"type": "array", "items": {"type": "string"}},
        "platforms": {"type": "array", "items": {"type": "string"}},
        "policy": {
            "type": "object",
            "properties": {
                "packages": {
                    "type": "object",
                    "patternProperties": {
                        "^[a-z][a-z0-9_-]*$": {"type": "integer", "minimum": 1}
                    },
                    "additionalProperties": False,
                },
                "default": {"type": "integer", "minimum": 1},
                "overrides": {
                    "type": "object",
                    "patternProperties": {
                        "^[a-z][a-z0-9_-]*": {"type": "string", "format": "date"}
                    },
                    "additionalProperties": False,
                },
                "exclude": {"type": "array", "items": {"type": "string"}},
                "ignored_violations": {
                    "type": "array",
                    "items": {"type": "string", "pattern": "^[a-z][a-z0-9_-]*$"},
                },
            },
            "required": [
                "packages",
                "default",
                "overrides",
                "exclude",
                "ignored_violations",
            ],
        },
    },
    "required": ["channels", "platforms", "policy"],
}


def find_release(releases, version):
    index = bisect.bisect_left(releases, version, key=lambda x: x.version)
    return releases[index]


def is_suitable_release(release):
    if release.timestamp is None:
        return False

    segments = release.version.segments()

    return all(
        isinstance(part, int) or part.startswith("post")
        for segment in segments
        for part in segment
    )


def first_release_of_each_minor(releases):
    # not every minor version has a x.y.0 release (e.g. netcdf4 1.7 starts at
    # 1.7.1), so use the first release of each minor version instead

    def major_minor_from_release(release):
        return release.version.extend_to_length(2).as_major_minor()

    first_releases = {
        name: min(group)
        for name, group in groupby(major_minor_from_release, releases).items()
    }
    return sorted(first_releases.values(), key=lambda release: release.timestamp)


@dataclass
class Policy:
    package_months: dict
    default_months: int

    channels: list[str] = field(default_factory=list)
    platforms: list[str] = field(default_factory=list)

    overrides: dict[str, Version] = field(default_factory=dict)

    ignored_violations: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)

    def minimum_version(self, today, package_name, releases):
        if (override := self.overrides.get(package_name)) is not None:
            return find_release(releases, version=override)

        suitable_releases = first_release_of_each_minor(
            release for release in releases if is_suitable_release(release)
        )
        if not suitable_releases:
            raise ValueError(f"Cannot find valid releases for {package_name}")

        policy_months = self.package_months.get(package_name, self.default_months)

        cutoff_date = today - relativedelta(months=policy_months)

        index = bisect.bisect_left(
            suitable_releases, cutoff_date, key=lambda x: x.timestamp.date()
        )

        return suitable_releases[index - 1 if index > 0 else 0]


def parse_policy(f):
    policy = yaml.safe_load(f)

    try:
        jsonschema.validate(instance=policy, schema=schema)
    except jsonschema.ValidationError as e:
        raise jsonschema.ValidationError(
            f"Invalid policy definition: {str(e)}"
        ) from None

    package_policy = policy["policy"]

    return Policy(
        channels=policy["channels"],
        platforms=policy["platforms"],
        exclude=package_policy["exclude"],
        package_months=package_policy["packages"],
        default_months=package_policy["default"],
        ignored_violations=package_policy["ignored_violations"],
        overrides=valmap(Version, package_policy["overrides"]),
    )


def find_policy_versions(policy, today, releases):
    return {
        name: policy.minimum_version(today, name, package_releases)
        for name, package_releases in releases.items()
    }
