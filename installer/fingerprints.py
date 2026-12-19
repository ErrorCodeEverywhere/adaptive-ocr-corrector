"""Derive the reusable runtime fingerprints only from the pinned downloads."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from assets import matches, identity, tree_digest, unpack_npm, unpack_wheel
from setup_core import VERSION, packages


def fingerprints(cache):
    with tempfile.TemporaryDirectory() as tmp:
        result = {"version": VERSION}
        for group in ("tess", "paddle"):
            folder = Path(tmp)/group
            folder.mkdir()
            for key, spec in packages(group).items():
                source = cache/identity(spec)[1]
                if not matches(source, spec):
                    raise ValueError("Missing verified archive for "+key)
                if group == "paddle":
                    unpack_wheel(source, folder)
                elif key == "node.exe":
                    shutil.copyfile(source, folder/key)
                else:
                    unpack_npm(source, folder/key)
            result[group] = tree_digest(folder)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    print(json.dumps(fingerprints(args.cache), indent=2))
