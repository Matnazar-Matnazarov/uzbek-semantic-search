#!/bin/sh
# Wait until the web container reports "healthy" and print the address of the app.
set -eu

get_var() {
    if [ -f .env ]; then sed -n "s/^$1=//p" .env | tail -n 1; fi
}

timeout="${WAIT_TIMEOUT:-900}"
elapsed=0
printf "Ilova ishga tushishi kutilmoqda"
while :; do
    container="$(docker compose ps -q web 2>/dev/null || true)"
    if [ -n "$container" ]; then
        status="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$container")"
        [ "$status" = "healthy" ] && break
    fi
    if [ "$elapsed" -ge "$timeout" ]; then
        echo
        echo "web ${timeout} soniyada tayyor bo'lmadi. Loglar: docker compose logs setup web" >&2
        exit 1
    fi
    printf "."
    sleep 5
    elapsed=$((elapsed + 5))
done
echo " tayyor."

case "$(get_var COMPOSE_FILE)" in
    *docker-compose.prod.yml*)
        site="$(get_var SITE_ADDRESS)"
        http_port="$(get_var HTTP_PORT)"
        https_port="$(get_var HTTPS_PORT)"
        case "$site" in
            "" | :*)
                suffix=""
                [ -z "$http_port" ] || [ "$http_port" = 80 ] || suffix=":$http_port"
                echo "Manzil: http://localhost$suffix (yoki http://<server-ip>$suffix)"
                ;;
            *)
                suffix=""
                [ -z "$https_port" ] || [ "$https_port" = 443 ] || suffix=":$https_port"
                echo "Manzil: https://$site$suffix"
                ;;
        esac
        ;;
    *)
        echo "Manzil: http://localhost:$(get_var APP_PORT | grep . || echo 8000)"
        ;;
esac
