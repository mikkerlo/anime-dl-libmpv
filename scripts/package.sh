#!/usr/bin/env bash
# Puts everything a release needs into dist/: the library with its headers and
# licence texts, and the complete source with the scripts that build it.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import json;print(json.load(open('manifest.json'))['version'])")
rm -rf dist work/package && mkdir -p dist work/package/licences

cp -r out/libmpv-2.dll out/include manifest.json work/licences.json work/package/
# The licence texts of every project the library contains.
python3 - <<'PY'
import json, pathlib, shutil
manifest = json.load(open("manifest.json"))
target = pathlib.Path("work/package/licences")
wanted = ("COPYING", "LICENSE", "LICENCE", "COPYRIGHT", "NOTICE", "FTL.TXT")
for source in manifest["sources"]:
    root = pathlib.Path("src") / source["name"]
    found = [f for f in [*root.iterdir(), *root.glob("LICENSES/*"), root / "docs/FTL.TXT", *root.glob("3rdparty/fast_float/LICENSE*")]
             if f.is_file() and f.name.upper().startswith(wanted) and f.suffix not in (".py", ".cfg")]
    if source["name"] == "win-iconv":
        found = [root / "readme.txt"]
    assert found, f"{source['name']} has no licence file"
    for f in found:
        out = target / source["name"] / f.relative_to(root)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, out)
PY
mkdir -p work/package/licences/toolchain
scripts/docker.sh bash -c 'cp /opt/toolchain/LICENSE.TXT work/package/licences/toolchain/LLVM.txt
  cp /opt/toolchain/x86_64-w64-mingw32/share/mingw32/COPYING.MinGW-w64-runtime.txt work/package/licences/toolchain/'
( cd work/package && zip -qr "../../dist/libmpv-$VERSION-win-x64.zip" . )

# Sorted and without times or owners, so the same sources give the same archive.
tar --sort=name --mtime=@1762300800 --owner=0 --group=0 --numeric-owner --exclude=__pycache__ \
  -cJf "dist/libmpv-$VERSION-source.tar.xz" \
  src scripts licences tests manifest.json Dockerfile README.md RELEASE.md LICENSE .gitignore .github
( cd dist && sha256sum * > SHA256SUMS && cat SHA256SUMS )
