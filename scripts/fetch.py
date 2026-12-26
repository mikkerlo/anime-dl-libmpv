#!/usr/bin/env python3
"""Checks out every source of manifest.json at its commit into src/.

The git folders are removed afterwards. Some projects ask git for their version,
and the published source has none: this way both give the same bytes."""
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DONE = ROOT / "src" / "fetched.json"


def git(*args, cwd):
    command = ["git", "-c", "advice.detachedHead=false", *args]
    return subprocess.run(command, cwd=cwd, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


def fetch(source, path):
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    git("init", "-q", cwd=path)
    git("remote", "add", "origin", source["url"], cwd=path)
    git("fetch", "-q", "--depth=1", "origin", source["commit"], cwd=path)
    git("checkout", "-q", "-f", "FETCH_HEAD", cwd=path)
    # Git itself checks the content against the commit; this checks the commit.
    assert git("rev-parse", "HEAD", cwd=path) == source["commit"], source["name"]
    if source.get("submodules"):
        git("submodule", "update", "-q", "--init", "--depth=1", *source["submodules"], cwd=path)
    for found in list(path.rglob(".git")):
        shutil.rmtree(found) if found.is_dir() else found.unlink()


def main():
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    for source in json.loads((ROOT / "manifest.json").read_text())["sources"]:
        if done.get(source["name"]) != source["commit"]:
            fetch(source, ROOT / "src" / source["name"])
            done[source["name"]] = source["commit"]
            DONE.write_text(json.dumps(done, indent=2))
        print(f"{source['name']:14} {source['version']:22} {source['commit'][:12]}")


if __name__ == "__main__":
    main()
