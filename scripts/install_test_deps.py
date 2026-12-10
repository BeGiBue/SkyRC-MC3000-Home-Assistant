"""Install the Python packages that the HA components we depend on need.

pytest-homeassistant-custom-component installs Home Assistant itself, but not
the requirements of the bluetooth, usb and frontend components.
"""

import json
import pathlib
import subprocess
import sys

import homeassistant

base = pathlib.Path(homeassistant.__file__).parent / "components"
reqs: set[str] = set()
for comp in ("bluetooth", "bluetooth_adapters", "usb", "frontend", "http"):
    manifest = json.loads((base / comp / "manifest.json").read_text())
    reqs.update(manifest.get("requirements", []))
print("Installing:", " ".join(sorted(reqs)))
subprocess.check_call([sys.executable, "-m", "pip", "install", *sorted(reqs)])
