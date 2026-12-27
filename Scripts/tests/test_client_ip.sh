#!/bin/zsh
# Client address behind Cloudflare: which address does infra/Caddyfile hand to the API for its per-client rate limits?
# Usage: Scripts/tests/test_client_ip.sh   (needs Docker; does not touch the running dashboard; exit 1 on a FAIL)
# Throwaway containers: Caddy with the real Caddyfile, and an "api" that answers with the X-Forwarded-For it received.
# Caddy sits on two networks, one numbered inside a Cloudflare range and one outside, so a client on each stands in for
# Cloudflare and for a direct visitor. Everything is removed at the end.
cd "${0:A:h}/../.."
export PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
img=$(sed -n 's/^ *image: \(caddy:[^ ]*\).*/\1/p' infra/docker-compose.yml)
t=rwclientip$$; fail=0
cleanup() { docker rm -f $t-web $t-api >/dev/null 2>&1; docker network rm $t-cf $t-direct >/dev/null 2>&1; }
trap cleanup EXIT INT TERM
docker network create --internal --subnet 131.0.72.0/24 $t-cf >/dev/null || exit 1        # inside Cloudflare's 131.0.72.0/22
docker network create --internal --subnet 198.18.72.0/24 $t-direct >/dev/null || exit 1   # not Cloudflare, not private
docker run -d --name $t-api --network $t-cf --network-alias api $img sh -c \
  'printf ":8080 {\nrespond \"{http.request.header.X-Forwarded-For}\"\n}\n" > /tmp/C && exec caddy run --config /tmp/C --adapter caddyfile' >/dev/null || exit 1
docker create --name $t-web --network $t-cf -v "$PWD/infra/Caddyfile:/etc/caddy/Caddyfile:ro" $img >/dev/null || exit 1
docker network connect $t-direct $t-web && docker start $t-web >/dev/null || exit 1
ip_of() { docker inspect $t-web --format "{{(index .NetworkSettings.Networks \"$t-$1\").IPAddress}}"; }
ask() { local net=$1; shift; docker run --rm --network $t-$net $img wget -qO- -T 5 "$@" "http://$(ip_of $net):8080/api/health"; }
check() { if [[ "$3" == ${~2} ]]; then echo "PASS  $1: $3"; else echo "FAIL  $1: got '$3', expected '$2'"; fail=1; fi; }
for i in {1..20}; do [[ -n "$(ask direct 2>/dev/null)" ]] && break; sleep 0.5; done
check "C1  through Cloudflare: the visitor's address" "203.0.113.7" "$(ask cf --header 'CF-Connecting-IP: 203.0.113.7' --header 'X-Forwarded-For: 203.0.113.7')"
check "C2  through Cloudflare, IPv6 visitor" "2001:db8::7" "$(ask cf --header 'CF-Connecting-IP: 2001:db8::7')"
check "C3  through Cloudflare with a forged X-Forwarded-For" "203.0.113.7" "$(ask cf --header 'CF-Connecting-IP: 203.0.113.7' --header 'X-Forwarded-For: 8.8.8.8, 203.0.113.7')"
check "C4  direct visitor forging both headers: the connection's own address" "198.18.72.*" "$(ask direct --header 'CF-Connecting-IP: 203.0.113.7' --header 'X-Forwarded-For: 8.8.8.8')"
echo "4 checks, $([[ $fail == 0 ]] && echo '0 failed' || echo 'FAILED')"
exit $fail
