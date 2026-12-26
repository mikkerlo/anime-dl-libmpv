#!/usr/bin/env python3
"""Checks out every source of manifest.json at its commit into src/."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent


def git(*args, cwd):
    subprocess.run(["git", "-c", "advice.detachedHead=false", *args], cwd=cwd, check=True)


def main():
    for source in json.loads((ROOT / "manifest.json").read_text())["sources"]:
        path = ROOT / "src" / source["name"]
        path.mkdir(parents=True, exist_ok=True)
        if not (path / ".git").exists():
            git("init", "-q", cwd=path)
            git("remote", "add", "origin", source["url"], cwd=path)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True)
        if head.stdout.strip() != source["commit"]:
            git("fetch", "-q", "--depth=1", "origin", source["commit"], cwd=path)
            git("checkout", "-q", "-f", "FETCH_HEAD", cwd=path)
        # Git itself checks the content against the commit; this checks the commit.
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True)
        assert head.stdout.strip() == source["commit"], source["name"]
        if source.get("submodules"):
            git("submodule", "update", "-q", "--init", "--depth=1", *source["submodules"], cwd=path)
        print(f"{source['name']:14} {source['version']:22} {source['commit'][:12]}")


if __name__ == "__main__":
    main()
