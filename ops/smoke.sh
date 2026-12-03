#!/usr/bin/env bash
set -euo pipefail
image=${1:?gateway image required}
dir=$(mktemp -d)
docker network create rs-smoke >/dev/null
trap 'docker rm -f rs-test-gateway rs-test-runtime >/dev/null 2>&1 || true; docker network rm rs-smoke >/dev/null; rm -rf "$dir"' EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=localhost' -addext 'subjectAltName=DNS:localhost' \
  -keyout "$dir/tls.key" -out "$dir/tls.crt" >/dev/null 2>&1
chmod 0444 "$dir"/tls.*
chmod 0755 "$dir"
docker run -d --name rs-test-runtime --network rs-smoke --network-alias runtime "$image" \
  sh -c 'mkdir -p /tmp/healthcheck; echo "{\"status\":\"ok\"}" >/tmp/healthcheck/health; exec python -m http.server 8080 --directory /tmp/healthcheck' >/dev/null
docker run -d --name rs-test-gateway --network rs-smoke -p 127.0.0.1::8443 -v "$dir:/tls:ro" \
  -e ENTRA_TENANT_ID=aa000000-0000-0000-0000-000000000001 -e ENTRA_AUDIENCE=aa000000-0000-0000-0000-000000000002 "$image" >/dev/null
port=$(docker port rs-test-gateway 8443/tcp | cut -d: -f2)
url="https://localhost:$port"
curl --fail --silent --show-error --retry 10 --retry-all-errors --retry-delay 1 --cacert "$dir/tls.crt" "$url/ready" | jq -e '.ready == true'
status=$(curl -sS -o /dev/null -w '%{http_code}' --cacert "$dir/tls.crt" -X POST "$url/v1/findings/select")
test "$status" = 401
docker stop rs-test-runtime >/dev/null
status=$(curl -sS -o /dev/null -w '%{http_code}' --cacert "$dir/tls.crt" "$url/ready")
test "$status" = 503
