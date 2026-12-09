#!/usr/bin/env bash
# Installs/updates the app from ~/collatz-golf (after deploy/sync.sh). Runs ON the box as yeyito.
set -euo pipefail
SRC=~/collatz-golf
sudo chown -R root:root /opt/golf/lean
# Trusted copy of everything the checker relies on; submissions never touch it.
sudo rm -rf /opt/golf/app.new && sudo mkdir -p /opt/golf/app.new
for f in lakefile.toml lean-toolchain lake-manifest.json Solution.lean README.md; do sudo cp "$SRC/$f" /opt/golf/app.new/; done
sudo cp -r "$SRC/challenge" "$SRC/checker" "$SRC/site" /opt/golf/app.new/
sudo chown -R root:root /opt/golf/app.new && sudo chmod -R a+rX,go-w /opt/golf/app.new
sudo rm -rf /opt/golf/app && sudo mv /opt/golf/app.new /opt/golf/app
sudo install -m 0755 -o root -g root "$SRC/checker/golf-run" /usr/local/sbin/golf-run
echo 'golf ALL=(root) NOPASSWD: /usr/local/sbin/golf-run' | sudo tee /etc/sudoers.d/golf >/dev/null
sudo chmod 0440 /etc/sudoers.d/golf && sudo visudo -cq
sudo install -d -o root -g root -m 0755 /srv/golf-jobs
sudo install -d -o root -g root -m 0700 /var/lib/golf-runner
sudo install -d -o golf -g golf -m 0755 /srv/golf /srv/golf/site
# Seed the records once; afterwards the bot owns them.
sudo test -f /var/lib/golf/records.json || sudo install -o golf -g golf -m 0644 "$SRC/records.json" /var/lib/golf/records.json
sudo cp "$SRC/deploy/Caddyfile" /etc/caddy/Caddyfile && sudo systemctl reload-or-restart caddy
sudo cp "$SRC/deploy/golfbot.service" /etc/systemd/system/ && sudo systemctl daemon-reload
sudo -u golf python3 -I -c 'import sys,json; sys.path.insert(0,"/opt/golf/app/checker"); import site_gen; site_gen.build(json.load(open("/var/lib/golf/records.json")),"/srv/golf/site","Yeyito777/collatz-golf")'
if sudo test -s /var/lib/golf/token; then sudo systemctl enable --now golfbot && sudo systemctl restart golfbot; fi
echo installed
