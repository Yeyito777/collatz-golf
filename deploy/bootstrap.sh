#!/usr/bin/env bash
# One-time box setup. Runs ON the box as yeyito (sudo) after deploy/sync.sh copied the repo to ~/collatz-golf.
# Installs: packages, users, the Lean toolchain (/opt/golf/lean), Mathlib's prebuilt cache (/opt/golf/packages),
# the app (/opt/golf/app), Caddy and the systemd units. All of /opt/golf is root-owned and read-only to others.
set -euo pipefail
SRC=~/collatz-golf
TOOLCHAIN="$(cat $SRC/lean-toolchain)"            # leanprover/lean4:v4.35.0-rc2
VER="${TOOLCHAIN#*:}"

sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq bubblewrap git curl ca-certificates zstd e2fsprogs \
    procps debian-keyring debian-archive-keyring apt-transport-https gpg >/dev/null
if ! command -v caddy >/dev/null; then
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --batch --yes --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null
    sudo apt-get update -qq && sudo apt-get install -y -qq caddy >/dev/null
fi

# Users: golf runs the bot and holds the repo token; golfbuild is the sandbox uid and owns nothing.
id golf >/dev/null 2>&1 || sudo useradd --system --home-dir /var/lib/golf --create-home --shell /usr/sbin/nologin golf
id golfbuild >/dev/null 2>&1 || sudo useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin golfbuild
sudo chmod 0700 /var/lib/golf

# Processes of other users are invisible (the bot's environment and command lines stay private).
grep -q hidepid /etc/fstab || echo 'proc /proc proc defaults,hidepid=invisible 0 0' | sudo tee -a /etc/fstab >/dev/null
sudo mount -o remount,hidepid=invisible /proc

# Lean toolchain, read-only.
if [ ! -x /opt/golf/lean/bin/lean ]; then
    tmp=$(mktemp -d)
    curl -sSfL -o $tmp/lean.tar.zst "https://github.com/leanprover/lean4/releases/download/$VER/lean-${VER#v}-linux.tar.zst"
    sudo mkdir -p /opt/golf && sudo tar -C /opt/golf -xf $tmp/lean.tar.zst
    sudo mv "/opt/golf/lean-${VER#v}-linux" /opt/golf/lean && sudo chown -R root:root /opt/golf/lean
    rm -rf $tmp
fi

# Mathlib and its dependencies, from the official cache, read-only. Built as yeyito in a scratch project.
if [ ! -d /opt/golf/packages/mathlib/.lake/build ]; then
    scratch=~/golf-base
    rm -rf $scratch && mkdir -p $scratch
    cp $SRC/lakefile.toml $SRC/lean-toolchain $SRC/lake-manifest.json $scratch/
    sed 's/@K@/2 ^ 163/' $SRC/challenge/Challenge.lean.in > $scratch/Challenge.lean
    # cache get, then one trusted build so every package-level artifact (traces, hashes) exists:
    # the sandbox mounts the packages read-only.
    (cd $scratch && PATH=/opt/golf/lean/bin:$PATH lake exe cache get && PATH=/opt/golf/lean/bin:$PATH lake build Challenge)
    sudo rm -rf /opt/golf/packages && sudo cp -a $scratch/.lake/packages /opt/golf/packages
    sudo chown -R root:root /opt/golf/packages && sudo chmod -R a+rX,go-w /opt/golf/packages
    rm -rf $scratch
fi
sudo chmod -R go-w /opt/golf

# State: bot state (golf only), runner state (root only), site (golf writes, caddy reads).
sudo install -d -o root -g root -m 0700 /var/lib/golf-runner
sudo install -d -o golf -g golf -m 0755 /srv/golf /srv/golf/site
