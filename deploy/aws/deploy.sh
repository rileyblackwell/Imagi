#!/usr/bin/env bash
# Deploy the current main to the Imagi server. Run ON the server, from anywhere:
#   ~/imagi/deploy/aws/deploy.sh            # pull main, rebuild, restart
#   ~/imagi/deploy/aws/deploy.sh --no-pull  # rebuild what's checked out
#
# One image serves both Django tiers, so they can never drift onto different
# commits. Migrations run on boot (migrate_locked), under an advisory lock.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
cd "$repo"

if [[ "${1:-}" != "--no-pull" ]]; then
  git fetch --quiet origin main
  git checkout --quiet main
  git reset --quiet --hard origin/main
fi

[[ -f "$here/.env" ]] || { echo "deploy/aws/.env is missing (copy .env.example)" >&2; exit 1; }

export GIT_COMMIT_SHA="$(git rev-parse HEAD)"
export GIT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"

cd "$here"
docker compose build backend
docker compose up -d --remove-orphans
docker image prune -f >/dev/null

echo "Deployed ${GIT_COMMIT_SHA:0:7}. Check: docker compose -f $here/docker-compose.yml ps"
