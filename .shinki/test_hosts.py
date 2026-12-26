"""Check every supported producer target before dispatch."""
import runpy
from pathlib import Path

ci = runpy.run_path(str(Path(__file__).with_name("core-ci.py")))
hosts = ci["build_hosts"]
assert set(hosts(ci["IOS"])) == set(ci["MACOS"])
assert hosts(ci["OHOS"]) == (ci["WINDOWS"],)
for target in ci["MACOS"]:
    assert hosts(target) == ci["MACOS"]
for target in ci["ANDROID"]:
    assert hosts(target) == (ci["LINUX"],)
for target in [ci["LINUX"], ci["WINDOWS"]]:
    assert hosts(target) == (target,)
