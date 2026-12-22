"""Exact release allocation for the reviewed art3m1s-core fork snapshot."""
import json
from pathlib import Path
import sys
import tomllib

SOURCE = "https://github.com/Alphaly2K/art3m1s-core"
SHA = "eead53799b3add392d8acd7a6f15a26e59147330"
TAG = "snapshot-eead53799b3a-shinki-17"


def check(repo, tag, record, root):
    expected = dict(adapter_branch="shinki", release_sequence=17,
                    upstream_identity=dict(repo=SOURCE, ref_kind="branch", ref_name="master", commit=SHA))
    if (repo != "Project-Shinkirou/art3m1s-core" or tag != TAG or record != expected
            or type(record["release_sequence"]) is not int):
        raise ValueError("unallocated fork snapshot")
    manifest = tomllib.loads((root / "crates/shinki-emu-art3m1s-core/Cargo.toml").read_text("utf8"))
    lock = manifest["package"]["metadata"]["shinki"]
    if lock["upstream"] != SOURCE or lock["upstream_revision"] != SHA:
        raise ValueError("wrong producer upstream revision")


if __name__ == "__main__":
    check(sys.argv[1], sys.argv[2], json.loads(Path(sys.argv[3]).read_bytes()), Path("."))
