#!/bin/sh
# Run against a built frontend image. No host ports or production services needed.
set -eu
image=${1:?Pass the frontend image name}
check_ip() {
    docker run --rm --network none --add-host backend:127.0.0.1 \
        -e TRUSTED_PROXY_IP="$1" -e EXPECTED="$2" "$image" sh -ec '
        echo "server { listen 8000; return 200 \$http_x_real_ip; }" > /etc/nginx/conf.d/echo.conf
        /docker-entrypoint.sh nginx -t
        nginx
        result=$(wget -qO- --header="X-Forwarded-For: 10.27.213.11, 10.27.213.11" http://127.0.0.1/api/admin/status)
        echo "Expected $EXPECTED, received $result"
        test "$result" = "$EXPECTED"
    '
}
check_ip "" 127.0.0.1
check_ip 192.0.2.1 127.0.0.1
check_ip 127.0.0.1 10.27.213.11

for value in '256.0.0.1' '0.0.0.0/0' '127.0.0.1;'; do
    if docker run --rm --network none --add-host backend:127.0.0.1 \
        -e TRUSTED_PROXY_IP="$value" "$image" nginx -t; then
        echo "Unexpectedly accepted $value" >&2
        exit 1
    fi
done
