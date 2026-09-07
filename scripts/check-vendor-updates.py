"""Report upstream versions for browser assets outside package-lock.json."""

import json
import re
import sys
from pathlib import Path
from urllib.request import urlopen


def main() -> int:
    """Fail visibly on outdated assets or unavailable registries; never edit pins."""
    source = Path("services/surfhub/scripts/fetch-vendor-js.sh").read_text()
    packages = dict(re.findall(r"unpkg\.com/([a-z.]+)@([0-9.]+)/", source))
    packages["plotly.js-dist-min"] = re.search(r"plotly-([0-9.]+)\.min\.js", source)[1]
    results = []
    for package, current in sorted(packages.items()):
        # Fixed HTTPS registry, package names parsed from the maintained script.
        with urlopen(
            f"https://registry.npmjs.org/{package}/latest", timeout=30
        ) as response:  # noqa: S310
            latest = json.load(response)["version"]
        results.append({"package": package, "current": current, "latest": latest})
    print(json.dumps(results, indent=2))  # noqa: T201
    return int(any(item["current"] != item["latest"] for item in results))


if __name__ == "__main__":
    sys.exit(main())
