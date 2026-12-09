#!/usr/bin/env bash
# Creates or updates the collatz.yeyito.dev A record on DNSimple. Usage: deploy/dns.sh IP
# Run on whale: secrets run --allow DNSIMPLE_ACCOUNT_ID --allow DNSIMPLE_ACCOUNT_ACCESS_TOKEN -- deploy/dns.sh IP
set -euo pipefail
IP="$1"; NAME="${DNS_NAME:-collatz}"; ZONE=yeyito.dev
api="https://api.dnsimple.com/v2/${DNSIMPLE_ACCOUNT_ID}/zones/${ZONE}/records"
auth="Authorization: Bearer ${DNSIMPLE_ACCOUNT_ACCESS_TOKEN}"
id=$(curl -sf --max-time 10 -H "$auth" -H "Accept: application/json" "$api?name=$NAME&type=A" |
    python3 -I -c 'import json,sys; d=json.load(sys.stdin)["data"]; print(d[0]["id"] if d else "")')
body="{\"name\":\"$NAME\",\"type\":\"A\",\"content\":\"$IP\",\"ttl\":300}"
if [[ -z "$id" ]]; then
    curl -sf --max-time 10 -X POST -H "$auth" -H "Accept: application/json" -H "Content-Type: application/json" -d "$body" "$api" >/dev/null
else
    curl -sf --max-time 10 -X PATCH -H "$auth" -H "Accept: application/json" -H "Content-Type: application/json" -d "$body" "$api/$id" >/dev/null
fi
echo "$NAME.$ZONE -> $IP"
