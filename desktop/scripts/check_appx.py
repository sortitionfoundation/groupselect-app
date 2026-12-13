#!/usr/bin/env python3
"""Check a built .appx against what Partner Center and the app expect.

Expected values come from electron-builder.yml and package.json, so there is one source of
truth. Pure standard library; reads the package as a zip (no installation, no Windows needed).

    python scripts/check_appx.py [path/to/GroupSelect-x.y.z-win-x64.appx]
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = {
    "f": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}


def builder_value(config: str, key: str) -> str:
    """A scalar from the `appx:` block of electron-builder.yml (no YAML library needed)."""
    block = config.split("\nappx:", 1)[1]
    block = re.split(r"\n\S", block, maxsplit=1)[0]  # up to the next top-level key
    m = re.search(rf"^\s+{key}:\s*(.+?)\s*$", block, re.M)
    if not m:
        raise SystemExit(f"{key} not found in the appx block of electron-builder.yml")
    return m.group(1).strip("\"'")


def main() -> int:
    appx = Path(sys.argv[1]) if len(sys.argv) > 1 else next(iter(sorted((ROOT / "dist").glob("*.appx"))), None)
    if appx is None or not appx.is_file():
        print("No .appx given or found under dist/", file=sys.stderr)
        return 2

    config = (ROOT / "electron-builder.yml").read_text(encoding="utf-8")
    version = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
    want = {k: builder_value(config, k) for k in
            ("identityName", "publisher", "publisherDisplayName", "applicationId", "displayName")}

    problems: list[str] = []

    def check(ok: bool, what: str) -> None:
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            problems.append(what)

    with zipfile.ZipFile(appx) as z:
        names = set(z.namelist())
        root = ET.fromstring(z.read("AppxManifest.xml"))

        ident = root.find("f:Identity", NS)
        check(ident is not None and ident.get("Name") == want["identityName"],
              f"Identity Name == {want['identityName']} (Partner Center: Product identity)")
        check(ident is not None and ident.get("Publisher") == want["publisher"],
              f"Identity Publisher == {want['publisher']}")
        # The Store needs a 4-part version whose last part is 0, higher than the last submission.
        check(ident is not None and ident.get("Version") == f"{version}.0",
              f"Identity Version == {version}.0")
        check(ident is not None and ident.get("ProcessorArchitecture") == "x64", "ProcessorArchitecture == x64")

        props = root.find("f:Properties", NS)
        check(props is not None and props.findtext("f:PublisherDisplayName", namespaces=NS) == want["publisherDisplayName"],
              f"PublisherDisplayName == {want['publisherDisplayName']}")
        check(props is not None and props.findtext("f:DisplayName", namespaces=NS) == want["displayName"],
              f"DisplayName == {want['displayName']}")
        description = (props.findtext("f:Description", namespaces=NS) or "") if props is not None else ""
        check(bool(description) and "electron" not in description.lower() and "ts/dist" not in description,
              f"Description is user-facing text (is: {description!r})")

        caps = [c.get("Name") for c in root.findall("f:Capabilities/rescap:Capability", NS)]
        check(caps == ["runFullTrust"], f"Capabilities == [runFullTrust] (is: {caps})")
        check(root.find("f:Dependencies/f:TargetDeviceFamily", NS).get("Name") == "Windows.Desktop",
              "TargetDeviceFamily == Windows.Desktop")

        app = root.find("f:Applications/f:Application", NS)
        check(app is not None and app.get("Id") == want["applicationId"], f"Application Id == {want['applicationId']}")
        exe = (app.get("Executable") or "").replace("\\", "/") if app is not None else ""
        check(exe in names, f"Executable {exe!r} is in the package")
        check(app is not None and app.get("EntryPoint") == "Windows.FullTrustApplication", "EntryPoint == Windows.FullTrustApplication")

        # Every logo the manifest names must be in the package.
        logos = [
            e.get(a)
            for e in root.iter()
            for a in ("Square150x150Logo", "Square44x44Logo", "Wide310x150Logo")
            if e.get(a)
        ] + [props.findtext("f:Logo", namespaces=NS)] if props is not None else []
        for logo in logos:
            check(logo.replace("\\", "/") in names, f"logo {logo} is in the package")

        # The packaged app serves its bundle from resources/site (see src/main.cjs: siteRoot()).
        for needed in ("app/resources/site/index.html", "app/resources/site/manifest.json", "app/resources/app.asar"):
            check(needed in names, f"{needed} is in the package")
        check(any(n.startswith("app/resources/site/pyodide-") and n.endswith("pyodide.asm.wasm") for n in names),
              "the Pyodide runtime is in the package")
        check(any("/numpy-" in n for n in names) and any("/pandas-" in n for n in names),
              "numpy and pandas are in the package")

    print(f"\n{appx.name}: {'all checks passed' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
