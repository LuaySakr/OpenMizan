#!/usr/bin/env bash
set -euo pipefail

# Validate required configuration. Exit 0 on permanent config errors so
# `restart: on-failure` stops cleanly with a readable message instead of looping.
missing=0
for var in GH_OWNER GH_REPO GH_RUNNER_PAT; do
  val="${!var:-}"
  if [ -z "$val" ] || [[ "$val" == replace_with_* ]] || [[ "$val" == *"YOUR_PAT"* ]]; then
    echo "ERROR: ${var} is missing or still set to a placeholder in .env.runner." >&2
    missing=1
  fi
done
if [ "$missing" -ne 0 ]; then
  echo "Copy .env.runner.example to .env.runner and configure a valid PAT (Administration: Read & Write)." >&2
  exit 0
fi

RUNNER_LABELS="${RUNNER_LABELS:-OpenMizan-local}"
RUNNER_NAME="${RUNNER_NAME_PREFIX:-openmizan}-$(hostname)"
REPO_URL="https://github.com/${GH_OWNER}/${GH_REPO}"
WORK_DIR="/home/runner/_work"
STOPPING=0
RUNNER_PID=""

api_post_token() {
  local endpoint="$1"
  local url="https://api.github.com/repos/${GH_OWNER}/${GH_REPO}/actions/runners/${endpoint}"
  local tmp_body
  tmp_body="$(mktemp)"
  local http_code="000"

  if http_code="$(curl -sS -o "$tmp_body" -w "%{http_code}" \
    -X POST \
    -H "Authorization: Bearer ${GH_RUNNER_PAT}" \
    -H "Accept: application/vnd.github+json" \
    -H "X-GitHub-Api-Version: 2022-11-28" \
    "$url")"; then
    :
  else
    rm -f "$tmp_body"
    echo "ERROR: Network failure calling GitHub runners API (${endpoint})." >&2
    return 1
  fi

  if [ "$http_code" = "201" ]; then
    local token
    token="$(jq -r '.token // empty' "$tmp_body")"
    rm -f "$tmp_body"
    if [ -z "$token" ]; then
      echo "ERROR: Empty token returned from ${endpoint}." >&2
      return 1
    fi
    printf '%s' "$token"
    return 0
  fi

  local msg
  msg="$(jq -r '.message // empty' "$tmp_body" 2>/dev/null || true)"
  rm -f "$tmp_body"

  if [ "$http_code" = "401" ] || [ "$http_code" = "403" ] || [ "$http_code" = "404" ]; then
    echo "ERROR: GitHub API returned HTTP ${http_code} for ${endpoint}: ${msg:-check GH_OWNER, GH_REPO, and GH_RUNNER_PAT permissions (Administration: Read & Write)}." >&2
    exit 0
  fi

  echo "ERROR: Transient GitHub API error HTTP ${http_code} for ${endpoint}: ${msg}" >&2
  return 1
}

clean_work_dir() {
  rm -rf "${WORK_DIR:?}"/* "${WORK_DIR:?}"/.[!.]* "${WORK_DIR:?}"/..?* 2>/dev/null || true
}

cleanup() {
  STOPPING=1
  echo "Received shutdown signal; deregistering runner ${RUNNER_NAME}..."
  if [ -n "$RUNNER_PID" ] && kill -0 "$RUNNER_PID" 2>/dev/null; then
    kill -TERM "$RUNNER_PID" 2>/dev/null || true
    for _ in $(seq 1 20); do
      if ! kill -0 "$RUNNER_PID" 2>/dev/null; then
        break
      fi
      sleep 1
    done
  fi
  if [ -f .runner ]; then
    if rem_token="$(api_post_token "remove-token" 2>/dev/null)"; then
      ./config.sh remove --token "$rem_token" >/dev/null 2>&1 || true
    fi
  fi
  clean_work_dir
  echo "Runner ${RUNNER_NAME} stopped cleanly."
  exit 0
}

trap cleanup TERM INT

echo "Starting ephemeral runner loop for ${REPO_URL} (name=${RUNNER_NAME}, labels=${RUNNER_LABELS})"

while [ "$STOPPING" -eq 0 ]; do
  clean_work_dir

  if ! reg_token="$(api_post_token "registration-token")"; then
    exit 1
  fi

  ./config.sh \
    --ephemeral \
    --unattended \
    --replace \
    --disableupdate \
    --url "$REPO_URL" \
    --token "$reg_token" \
    --name "$RUNNER_NAME" \
    --labels "$RUNNER_LABELS" \
    --work "$WORK_DIR"

  run_rc=0
  ./run.sh &
  RUNNER_PID=$!
  wait "$RUNNER_PID" || run_rc=$?
  RUNNER_PID=""

  if [ "$STOPPING" -eq 1 ]; then
    break
  fi

  if [ "$run_rc" -ne 0 ]; then
    echo "Runner exited with status ${run_rc}; cleaning workspace and retrying..." >&2
  fi

  clean_work_dir
  sleep 2
done
