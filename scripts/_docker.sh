# Voert de rest van het script uit in de container als we op de host draaien.
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export WEIT_UID="$(id -u)" WEIT_GID="$(id -g)"
in_container() {
  if [[ -n "${WEIT_CONTAINER:-}" ]]; then "$@"
  else docker compose run --rm --no-deps report "$@"; fi
}
