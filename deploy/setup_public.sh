#!/usr/bin/env bash
# Guided setup for the public release on a Docker server.
#   bash deploy/setup_public.sh           ask for settings, write .env.public, check it
#   bash deploy/setup_public.sh --start   also build and start the site and news worker
# Secrets are written only to .env.public (owner-readable, ignored by Git) and never shown.
set -euo pipefail
cd "$(dirname "$0")/.."
file=.env.public
compose=(docker compose --env-file "$file" -f compose.yaml -f compose.public.yaml --profile public-edge --profile news)

fail() { echo "Error: $*" >&2; exit 1; }
[[ $# -eq 0 || ( $# -eq 1 && $1 == --start ) ]] || fail "The only option is --start."
command -v docker >/dev/null || fail "Install Docker first: https://docs.docker.com/engine/install/"
docker compose version >/dev/null 2>&1 || fail "Install the Docker Compose plugin first."

ask() { # variable, question, pattern, hint
  local value
  while true; do
    read -rp "$2: " value || fail "No answer given."
    [[ $value =~ $3 ]] && break
    echo "  $4"
  done
  printf -v "$1" %s "$value"
}
random_hex() { od -An -N32 -tx1 /dev/urandom | tr -d ' \n'; }

if [[ -e $file ]]; then
  echo "Using the settings already in $file."
else
  email='^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'
  ask domain "Domain name, such as news.example.com" '^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$' "Enter it in lowercase, without https:// or a slash."
  ask contact "Public contact email (shown on the privacy page)" "$email" "Enter one email address."
  ask tls "Private email for HTTPS certificate notices" "$email" "Enter one email address."
  while true; do
    read -rsp "OpenAI API key (hidden while you type): " key || fail "No answer given."
    echo
    [[ $key =~ ^sk-[A-Za-z0-9_-]{16,}$ ]] && break
    echo "  An OpenAI key starts with sk-. Don't enter an account password."
  done

  umask 077
  draft=$(mktemp .env.public.XXXXXX)
  trap 'rm -f "$draft"' EXIT
  while IFS= read -r line || [[ -n $line ]]; do
    case $line in
      SYNAPTIX_DB_PASSWORD=*) line="SYNAPTIX_DB_PASSWORD=$(random_hex)" ;;
      SYNAPTIX_PUBLIC_SESSION_KEY=*) line="SYNAPTIX_PUBLIC_SESSION_KEY=$(random_hex)" ;;
      OPENAI_API_KEY=*) line="OPENAI_API_KEY=$key" ;;
      SYNAPTIX_DOMAIN=*) line="SYNAPTIX_DOMAIN=$domain" ;;
      SYNAPTIX_CONTACT_EMAIL=*) line="SYNAPTIX_CONTACT_EMAIL=$contact" ;;
      SYNAPTIX_TLS_EMAIL=*) line="SYNAPTIX_TLS_EMAIL=$tls" ;;
      SYNAPTIX_ENABLE_AUTO_REFRESH=*) line="SYNAPTIX_ENABLE_AUTO_REFRESH=1" ;;
    esac
    printf '%s\n' "$line"
  done < .env.example > "$draft"
  mv -n "$draft" "$file"
  echo "Saved $file. Keep a private backup: the database password in it can't be recovered."
fi

chmod 600 "$file"
"${compose[@]}" config --quiet || fail "The settings are incomplete. Nothing was started."
echo "Settings are valid."

if [[ ${1:-} != --start ]]; then
  echo "Nothing is running yet. When the domain points to this server and the launch review is done, run:"
  echo "  bash deploy/setup_public.sh --start"
  exit
fi

read -rp "This opens the site to the public and allows paid OpenAI calls. Type yes to continue: " answer || answer=
[[ $answer == yes ]] || fail "Stopped. Nothing was started."
"${compose[@]}" up -d --build --wait --wait-timeout 900 || fail "Startup did not finish. See: docker compose --env-file $file -f compose.yaml -f compose.public.yaml logs"
echo "Synaptix is running at https://$(sed -n 's/^SYNAPTIX_DOMAIN=//p' "$file"). The first stories take a few minutes."
