#!/usr/bin/env bash
# Download reviewed standalone tools into ignored data/, never the app image.
set -euo pipefail
[[ $# == 1 ]] || exit 1
case "$1" in
    actionlint)
        url=https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz
        sha=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
        ;;
    trivy)
        url=https://github.com/aquasecurity/trivy/releases/download/v0.74.0/trivy_0.74.0_Linux-64bit.tar.gz
        sha=2ae6fe3ee734b7fdf11335663e18c75ea12dccc76062f09f164a3b0f8be4371a
        ;;
    *) exit 1 ;;
esac
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || exit 1
mkdir -p data/ci-tools
archive=$(mktemp data/ci-tools/download.XXXXXX)
trap 'rm -f "$archive"' EXIT
curl --fail --silent --show-error --location --connect-timeout 15 --max-time 180 "$url" -o "$archive"
printf '%s  %s\n' "$sha" "$archive" | sha256sum --check
tar -xzf "$archive" -C data/ci-tools "$1"
"data/ci-tools/$1" --version
