#!/bin/sh
set -eu

# Nginx includes conf.d/*.conf at HTTP scope. Reset on every container start.
conf=/etc/nginx/conf.d/trusted-proxy.conf
ip=${TRUSTED_PROXY_IP:-}
: > "$conf"
[ -n "$ip" ] || exit 0

# Never interpolate an unchecked environment value into Nginx configuration.
case "$ip" in
    *[!0-9.]*) valid=no ;;
    *)
        valid=$(printf '%s\n' "$ip" | awk -F '[.]' '
            NF != 4 { exit }
            {
                for (i = 1; i <= 4; i++)
                    if ($i == "" || length($i) > 3 || $i ~ /^0[0-9]/ || $i > 255) exit
                print "yes"
            }')
        ;;
esac
if [ "$valid" != yes ]; then
    echo "Invalid TRUSTED_PROXY_IP: expected one IPv4 address or an empty value" >&2
    exit 1
fi

cat > "$conf" <<CONFIG
set_real_ip_from $ip;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
CONFIG
