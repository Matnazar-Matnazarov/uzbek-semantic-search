#!/bin/sh
# Create or update .env without touching values the operator has already set.
#
#   scripts/configure_env.sh local                 # local run, app on http://localhost:APP_PORT
#   scripts/configure_env.sh prod                  # Caddy on port 80 (plain HTTP, any host/IP)
#   scripts/configure_env.sh prod search.example.uz  # Caddy with automatic HTTPS for the domain
#
# Placeholder secrets from .env.example are replaced with random values. The selected
# mode is stored as COMPOSE_FILE, so plain "docker compose ..." commands use it as well.
set -eu

mode="${1:-local}"
domain="${2:-}"
env_file=".env"

random_hex() {
    head -c "$1" /dev/urandom | od -An -tx1 | tr -d ' \n'
}

get_var() {
    sed -n "s/^$1=//p" "$env_file" | tail -n 1
}

set_var() {
    if grep -q "^$1=" "$env_file"; then
        awk -v key="$1" -v value="$2" \
            'index($0, key "=") == 1 { print key "=" value; next } { print }' \
            "$env_file" > "$env_file.tmp"
        cat "$env_file.tmp" > "$env_file"
        rm -f "$env_file.tmp"
    else
        printf '%s=%s\n' "$1" "$2" >> "$env_file"
    fi
}

if [ ! -f "$env_file" ]; then
    cp .env.example "$env_file"
    chmod 600 "$env_file"
    echo ".env yaratildi (.env.example asosida)."
fi

case "$(get_var DJANGO_SECRET_KEY)" in
    "" | change-me*)
        set_var DJANGO_SECRET_KEY "$(random_hex 32)"
        echo "DJANGO_SECRET_KEY: tasodifiy kalit yozildi."
        ;;
esac

case "$(get_var POSTGRES_PASSWORD)" in
    "" | change-me*)
        set_var POSTGRES_PASSWORD "$(random_hex 16)"
        echo "POSTGRES_PASSWORD: tasodifiy parol yozildi."
        ;;
esac

case "$mode" in
    local)
        set_var COMPOSE_FILE "docker-compose.yml"
        echo "Rejim: lokal (ilova to'g'ridan-to'g'ri APP_PORT=$(get_var APP_PORT) portida)."
        ;;
    prod)
        set_var COMPOSE_FILE "docker-compose.yml:docker-compose.prod.yml"
        if [ -n "$domain" ]; then
            if ! printf '%s' "$domain" | grep -Eq '^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$'; then
                echo "Noto'g'ri domen: $domain (masalan: search.example.uz)" >&2
                exit 1
            fi
            set_var SITE_ADDRESS "$domain"
            set_var DJANGO_ALLOWED_HOSTS "$domain"
            set_var DJANGO_CSRF_TRUSTED_ORIGINS "https://$domain"
            set_var DJANGO_HTTPS 1
            echo "Rejim: production, https://$domain (Caddy sertifikatni avtomatik oladi)."
        else
            [ -n "$(get_var SITE_ADDRESS)" ] || set_var SITE_ADDRESS ":80"
            echo "Rejim: production, Caddy manzili: $(get_var SITE_ADDRESS)"
        fi
        ;;
    *)
        echo "Foydalanish: $0 local | prod [domen]" >&2
        exit 2
        ;;
esac
