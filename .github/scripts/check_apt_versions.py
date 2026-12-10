"""Check the declared dependency ranges against the Ubuntu APT packages.

Every pysdmx requirement (core and extras) that Ubuntu publishes as an APT
package must satisfy the range declared in ``pyproject.toml``.

The declared ranges state the versions pysdmx works with, not the ones
without known vulnerabilities, so security is checked here instead: a
version below the secure minimum of its dependency is accepted only when
it comes from the security pocket of the release, where Ubuntu backports
the fixes.
"""

import os
import platform
import re
import subprocess
import sys
import tomllib

from packaging.requirements import Requirement
from packaging.version import Version

# PyPI distribution name → APT package name, when not python3-<name>.
APT_ALIAS = {"python-dateutil": "python3-dateutil"}

# Lowest upstream version of each dependency without known vulnerabilities.
SECURE_MINIMUM = {"lxml": Version("6.1.0")}


def requirements() -> list[Requirement]:
    """Return the pysdmx requirements that apply to this platform."""
    with open("pyproject.toml", "rb") as f:
        project = tomllib.load(f)["project"]
    declared = list(project["dependencies"])
    for extra in project["optional-dependencies"].values():
        declared.extend(extra)
    reqs = [Requirement(r) for r in dict.fromkeys(declared)]
    return [r for r in reqs if not r.marker or r.marker.evaluate()]


def apt_version(package: str) -> tuple[str, str]:
    """Return the APT version of a package and the origins publishing it.

    The version is the installed one or, when the package is not
    installed, the installation candidate. It is empty if APT does not
    know the package.
    """
    out = subprocess.run(  # noqa: S603
        ["/usr/bin/apt-cache", "policy", package],
        capture_output=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"},
        text=True,
    ).stdout
    fields = dict(
        re.findall(r"^  (Installed|Candidate): (\S+)$", out, re.MULTILINE)
    )
    for field in ("Installed", "Candidate"):
        version = fields.get(field, "(none)")
        if version != "(none)":
            break
    else:
        return "", ""
    origins = re.search(
        rf"^ (?:\*\*\*|   ) {re.escape(version)} -?\d+\n((?: {{8}}.*\n?)*)",
        out,
        re.MULTILINE,
    )
    return version, origins.group(1) if origins else ""


def check(req: Requirement, release: str) -> tuple[bool, str]:
    """Check a requirement, returning the outcome and its description."""
    package = APT_ALIAS.get(req.name, f"python3-{req.name}")
    version, origins = apt_version(package)
    if not version:
        return True, f"{req.name}: not an APT package, skipped"
    # Debian version ([epoch:]upstream[+repack][-revision]) → upstream.
    upstream = Version(re.findall(r"^(?:\d+:)?(\d+(?:\.\d+)*)", version)[0])
    found = f"{req.name}: {package} {version}"
    if upstream not in req.specifier:
        return False, f"{found} is outside the declared {req.specifier}"
    secure = SECURE_MINIMUM.get(req.name)
    if secure is None or upstream >= secure:
        return True, f"{found} satisfies {req.specifier}"
    if f" {release}-security/" in origins:
        return True, (
            f"{found} satisfies {req.specifier} "
            f"(below {secure}, patched in {release}-security)"
        )
    return False, f"{found} is below {secure} and not from {release}-security"


def main() -> int:
    """Check every requirement and report the ones that fail."""
    release = platform.freedesktop_os_release()["VERSION_CODENAME"]
    failed = False
    for req in requirements():
        ok, description = check(req, release)
        print(description if ok else f"::error::{description}")
        failed = failed or not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
