#!/bin/sh
# Publishes a Tuned Team version for Homebrew: pushes main, tags vX.Y.Z, then points the
# formula in zdzislawbela/homebrew-tap (~/repos/priv/homebrew-tap) at the new tag and pushes it
# (creating the tap repo on GitHub the first time).
#   sh release.sh 0.2.0
set -e
v=${1:?usage: sh release.sh 0.2.0}
here=$(cd "$(dirname "$0")" && pwd)
tap=${TUNED_TAP_DIR:-$HOME/repos/priv/homebrew-tap}

# Nothing merged since the last release tag: no new release (finishing that same tag again is fine).
last=$(git -C "$here" describe --tags --abbrev=0 --match 'v*' 2>/dev/null || true)
if [ -n "$last" ] && [ "$last" != "v$v" ] && [ -z "$(git -C "$here" rev-list "$last..HEAD")" ]; then
  echo "No commits since $last: nothing to release."
  exit 0
fi

# People read what a version brings in CHANGELOG.md: no entry, no release.
if ! grep -q "^## $v\( \|$\)" "$here/CHANGELOG.md" 2>/dev/null; then
  echo "CHANGELOG.md has no \"## $v\" entry: write what this version brings first." >&2
  exit 1
fi

# The version the program reports (tunedteam --version, start screen).
if [ "$(cat "$here/VERSION" 2>/dev/null)" != "$v" ]; then
  echo "$v" > "$here/VERSION"
  git -C "$here" commit -q -m "Release $v" -- VERSION
fi
git -C "$here" push origin main
if git -C "$here" rev-parse -q --verify "refs/tags/v$v" >/dev/null; then
  echo "Tag v$v already exists, using it."
else
  git -C "$here" tag "v$v"
fi
git -C "$here" push origin "v$v"

url="https://github.com/zdzislawbela/tunedteam/archive/refs/tags/v$v.tar.gz"
# The tarball must really download: a failed curl in a pipe would hash nothing and push a broken formula.
tarball=$(mktemp)
ok=
for try in 1 2 3 4 5; do
  if curl -fsSL --max-time 120 -o "$tarball" "$url" && [ -s "$tarball" ]; then ok=1; break; fi
  echo "Download of $url failed (try $try), retrying." >&2
  sleep 10
done
if [ -z "$ok" ]; then
  rm -f "$tarball"
  echo "Could not download $url: the tag is pushed, the formula is not changed. Run sh release.sh $v again." >&2
  exit 1
fi
sha=$(shasum -a 256 "$tarball" | cut -d' ' -f1)
rm -f "$tarball"
sed -i '' -e "s|^  url \".*\"|  url \"$url\"|" -e "s|^  sha256 \".*\"|  sha256 \"$sha\"|" "$tap/Formula/tunedteam.rb"
git -C "$tap" add -A
git -C "$tap" commit -q -m "tunedteam $v"
if git -C "$tap" remote get-url origin >/dev/null 2>&1; then
  git -C "$tap" push origin main
else
  gh repo create zdzislawbela/homebrew-tap --public --source "$tap" --push --description "Homebrew formulas"
fi
echo "Released tunedteam $v: brew install zdzislawbela/tap/tunedteam"
