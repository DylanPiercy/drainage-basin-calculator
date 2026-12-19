#!/usr/bin/env bash
#
# Author: Dylan Piercy <dylan.piercy@ba.com>
#
# Installs pre-commit (via Homebrew if not already installed), then sets up
# a tracked git hook (.githooks/pre-commit) in the repo this script is run
# from, so the hook is committed to the repo and all users get it without
# each having to run `pre-commit install` themselves.
#
# Usage:
#   cd /path/to/repo && /path/to/precommit.sh
#
# Steps:
#   1. Resolve the repo this script is being run from.
#   2. Check Homebrew is installed (fail with install instructions if not).
#   3. Install pre-commit via Homebrew if missing, or upgrade it if present.
#   4. Create the repo's .pre-commit-config.yaml with the standard hooks if
#      missing; if it's managed by this script, regenerate it when its
#      version is older than PRECOMMIT_CONFIG_VERSION below (leaving it
#      alone if already up to date or newer); if unmanaged, ask y/N before
#      overwriting it.
#   5. Do the same version-checked create/regenerate/ask-before-overwrite for
#      the repo's .ruff.toml, versioned separately via RUFF_TOML_CONFIG_VERSION.
#   6. Do the same version-checked create/regenerate/ask-before-overwrite for
#      the repo's pyrightconfig.json, versioned separately via PYRIGHT_CONFIG_VERSION.
#   7. Add .ruff_cache/ to the repo's .gitignore if not already present.
#   8. Temporarily unset core.hooksPath globally, so the hook is generated
#      into the default .git/hooks location instead of being redirected.
#   9. In that repo: run `pre-commit install`, then move the generated
#      .git/hooks/pre-commit hook into .githooks/pre-commit.
#   10. Re-enable core.hooksPath globally, pointing it at .githooks, so git
#       uses the tracked hook going forward.

set -euo pipefail

BLUE='\033[0;34m'
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
NC='\033[0m'

# Bump these to force-regenerate the managed config below on everyone's next run.
RUFF_TOML_CONFIG_VERSION=3
PRECOMMIT_CONFIG_VERSION=4
PYRIGHT_CONFIG_VERSION=1

# Repeatedly prompts until the user answers y or n (empty/invalid input re-prompts).
confirm_strict() {
  local reply
  while true; do
    read -r -p "$(echo -e "${YELLOW}? $1 [y/N] ❯ ${NC}")" reply
    case "$reply" in
      [Yy]) return 0 ;;
      [Nn]) return 1 ;;
    esac
  done
}

STEP_TOTAL=10
STEP_CURRENT=0
STEP_DESC=""

on_error() {
  local exit_code=$?
  echo ""
  echo -e "${RED}FAILED at step [${STEP_CURRENT}/${STEP_TOTAL}]: ${STEP_DESC} (exit code ${exit_code})${NC}" >&2
  # Best-effort: don't leave hooks disabled just because a later step failed.
  git config --global core.hooksPath .githooks 2>/dev/null || true
  exit "${exit_code}"
}
trap on_error ERR

# step <description> <command...> - prints progress, then runs the command
step() {
  STEP_CURRENT=$((STEP_CURRENT + 1))
  STEP_DESC="$1"
  shift
  echo ""
  echo -e "${BLUE}[${STEP_CURRENT}/${STEP_TOTAL}]${NC} ${STEP_DESC}"
  "$@"
}

resolve_repo() {
  REPO_DIR="$(git rev-parse --show-toplevel 2>/dev/null)" || {
    echo -e "${RED}Error: not inside a git repository.${NC}" >&2
    exit 1
  }
  echo -e "    ${YELLOW}repo:${NC} $(basename "$REPO_DIR")"
}

check_homebrew() {
  if ! command -v brew &>/dev/null; then
    echo -e "${RED}Error: Homebrew is not installed.${NC}" >&2
    echo -e "${RED}Please install Homebrew from https://brew.sh and re-run this script.${NC}" >&2
    exit 1
  fi
  echo -e "    ${YELLOW}homebrew found${NC}"
}

install_or_upgrade_precommit() {
  if ! command -v pre-commit &>/dev/null; then
    echo -e "    ${YELLOW}pre-commit not found; installing via Homebrew...${NC}"
    if ! brew install pre-commit; then
      echo -e "${RED}Error: failed to install pre-commit via Homebrew.${NC}" >&2
      exit 1
    fi
    echo -e "    ${YELLOW}installed $(pre-commit --version)${NC}"
  else
    local version_before version_after upgrade_err
    version_before="$(pre-commit --version)"
    echo -e "    ${YELLOW}${version_before} already installed; upgrading...${NC}"
    if ! upgrade_err="$(brew upgrade pre-commit 2>&1 >/dev/null)"; then
      if echo "$upgrade_err" | grep -q "already installed"; then
        echo -e "    ${YELLOW}already up to date: ${version_before}${NC}"
      else
        echo -e "${RED}Error: failed to upgrade pre-commit via Homebrew.${NC}" >&2
        echo "$upgrade_err" >&2
        exit 1
      fi
    else
      version_after="$(pre-commit --version)"
      if [[ "$version_after" == "$version_before" ]]; then
        echo -e "    ${YELLOW}already up to date: ${version_after}${NC}"
      else
        echo -e "    ${YELLOW}upgraded ${version_before} -> ${version_after}${NC}"
      fi
    fi
  fi
}

ignore_ruff_cache() {
  (
    cd "$REPO_DIR"
    local gitignore=".gitignore"
    touch "$gitignore"
    if grep -qxF ".ruff_cache" "$gitignore" || grep -qxF ".ruff_cache/" "$gitignore"; then
      echo -e "    ${YELLOW}.ruff_cache already in .gitignore${NC}"
    else
      printf '\n# ruff cache\n.ruff_cache/\n' >>"$gitignore"
      echo -e "    ${YELLOW}.ruff_cache/ added to .gitignore${NC}"
    fi
  )
}

# Extracts the managed-file version from a file's first line, or empty if unmanaged.
managed_version() {
  head -n1 "$1" 2>/dev/null | grep -oE '^(#|//) Managed by precommit\.sh \(v([0-9]+)\)' | grep -oE '[0-9]+' || true
}

write_ruff_toml() {
  cat >.ruff.toml <<EOF
# Managed by precommit.sh (v${RUFF_TOML_CONFIG_VERSION}) - safe to regenerate, hand edits will be overwritten.
line-length = 119
target-version = "py314"

[lint]
select = [
    "E",   # pycodestyle errors
    "W",   # pycodestyle warnings
    "F",   # pyflakes
    "I",   # isort
    "UP",  # pyupgrade
    "B",   # flake8-bugbear
    "C4",  # flake8-comprehensions
    "SIM", # flake8-simplify
    "RUF", # ruff-specific rules
]
ignore = [
    "SIM112", # env var names are fixed by Lambda's environment config, not renameable
]

[format]
docstring-code-format = true
EOF
}

update_ruff_toml() {
  (
    cd "$REPO_DIR"
    local existing_version
    existing_version="$(managed_version .ruff.toml)"
    if [[ ! -f .ruff.toml ]]; then
      write_ruff_toml
      echo -e "    ${YELLOW}.ruff.toml created (v${RUFF_TOML_CONFIG_VERSION})${NC}"
    elif [[ -z "$existing_version" ]]; then
      if confirm_strict ".ruff.toml already exists and isn't managed by this script - overwrite it?"; then
        write_ruff_toml
        echo -e "    ${YELLOW}.ruff.toml overwritten (v${RUFF_TOML_CONFIG_VERSION})${NC}"
      else
        echo -e "    ${YELLOW}.ruff.toml left untouched${NC}"
      fi
    elif [[ "$existing_version" == "$RUFF_TOML_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}.ruff.toml already up to date (v${RUFF_TOML_CONFIG_VERSION})${NC}"
    elif [[ "$existing_version" -gt "$RUFF_TOML_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}.ruff.toml is v${existing_version}, newer than this script's v${RUFF_TOML_CONFIG_VERSION} - leaving it untouched${NC}"
    else
      write_ruff_toml
      echo -e "    ${YELLOW}.ruff.toml updated v${existing_version} -> v${RUFF_TOML_CONFIG_VERSION}${NC}"
    fi
  )
}

has_terraform_files() {
  [[ -d "$REPO_DIR/terraform" ]]
}

has_python_files() {
  find "$REPO_DIR" -path "$REPO_DIR/.git" -prune -o -type f -name '*.py' -print -quit | grep -q .
}

add_terraform_precommits() {
  cat <<'EOF'
  # Terraform
  - repo: https://github.com/antonbabenko/pre-commit-terraform
    rev: v1.92.0
    hooks:
      - id: terraform_fmt
        name: Terraform Format
        args:
          - --args=-recursive
          - --args=-write=true
EOF
}

add_python_precommits() {
  cat <<'EOF'
  # Ruff
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.16.7
    hooks:
      - id: ruff
        name: Ruff Lint
        args: [--fix]
        exclude: ^(tests|local|docs)/
      - id: ruff-format
        name: Ruff Format
        exclude: ^(tests|local|docs)/

  # Basedpyright
  - repo: https://github.com/detachhead/basedpyright-pre-commit-mirror
    rev: 1.40.2
    hooks:
      - id: basedpyright
        name: Basedpyright
        exclude: ^(tests|local|docs)/
EOF
}

write_precommit_config() {
  local hooks="" block
  if has_terraform_files; then
    block="$(add_terraform_precommits)"
    hooks="$block"
  fi
  if has_python_files; then
    block="$(add_python_precommits)"
    if [[ -n "$hooks" ]]; then
      hooks+=$'\n\n'
    fi
    hooks+="$block"
  fi
  if [[ -z "$hooks" ]]; then
    cat >.pre-commit-config.yaml <<EOF
# Managed by precommit.sh (v${PRECOMMIT_CONFIG_VERSION}) - safe to regenerate, hand edits will be overwritten.
repos: []
EOF
  else
    cat >.pre-commit-config.yaml <<EOF
# Managed by precommit.sh (v${PRECOMMIT_CONFIG_VERSION}) - safe to regenerate, hand edits will be overwritten.
repos:
${hooks}
EOF
  fi
}

if_python_files() {
  if has_python_files; then
    "$@"
  else
    echo -e "    ${YELLOW}No Python files found; skipping${NC}"
  fi
}

update_precommit_config() {
  (
    cd "$REPO_DIR"
    local existing_version
    existing_version="$(managed_version .pre-commit-config.yaml)"
    if [[ ! -f .pre-commit-config.yaml ]]; then
      write_precommit_config
      echo -e "    ${YELLOW}.pre-commit-config.yaml created (v${PRECOMMIT_CONFIG_VERSION})${NC}"
    elif [[ -z "$existing_version" ]]; then
      if confirm_strict ".pre-commit-config.yaml already exists and isn't managed by this script - overwrite it?"; then
        write_precommit_config
        echo -e "    ${YELLOW}.pre-commit-config.yaml overwritten (v${PRECOMMIT_CONFIG_VERSION})${NC}"
      else
        echo -e "    ${YELLOW}.pre-commit-config.yaml left untouched${NC}"
      fi
    elif [[ "$existing_version" == "$PRECOMMIT_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}.pre-commit-config.yaml already up to date (v${PRECOMMIT_CONFIG_VERSION})${NC}"
    elif [[ "$existing_version" -gt "$PRECOMMIT_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}.pre-commit-config.yaml is v${existing_version}, newer than this script's v${PRECOMMIT_CONFIG_VERSION} - leaving it untouched${NC}"
    else
      write_precommit_config
      echo -e "    ${YELLOW}.pre-commit-config.yaml updated v${existing_version} -> v${PRECOMMIT_CONFIG_VERSION}${NC}"
    fi
  )
}

write_pyright_config() {
  cat >pyrightconfig.json <<EOF
// Managed by precommit.sh (v${PYRIGHT_CONFIG_VERSION}) - safe to regenerate, hand edits will be overwritten.
{
  "typeCheckingMode": "basic",
  "reportDeprecated": "error"
}
EOF
}

update_pyright_config() {
  (
    cd "$REPO_DIR"
    local existing_version
    existing_version="$(managed_version pyrightconfig.json)"
    if [[ ! -f pyrightconfig.json ]]; then
      write_pyright_config
      echo -e "    ${YELLOW}pyrightconfig.json created (v${PYRIGHT_CONFIG_VERSION})${NC}"
    elif [[ -z "$existing_version" ]]; then
      if confirm_strict "pyrightconfig.json already exists and isn't managed by this script - overwrite it?"; then
        write_pyright_config
        echo -e "    ${YELLOW}pyrightconfig.json overwritten (v${PYRIGHT_CONFIG_VERSION})${NC}"
      else
        echo -e "    ${YELLOW}pyrightconfig.json left untouched${NC}"
      fi
    elif [[ "$existing_version" == "$PYRIGHT_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}pyrightconfig.json already up to date (v${PYRIGHT_CONFIG_VERSION})${NC}"
    elif [[ "$existing_version" -gt "$PYRIGHT_CONFIG_VERSION" ]]; then
      echo -e "    ${YELLOW}pyrightconfig.json is v${existing_version}, newer than this script's v${PYRIGHT_CONFIG_VERSION} - leaving it untouched${NC}"
    else
      write_pyright_config
      echo -e "    ${YELLOW}pyrightconfig.json updated v${existing_version} -> v${PYRIGHT_CONFIG_VERSION}${NC}"
    fi
  )
}

unset_hooks_path() {
  # core.hooksPath must be unset while generating the hook, since pre-commit
  # writes to .git/hooks and git would otherwise look in .githooks instead.
  local unset_status=0
  git config --global --unset-all core.hooksPath || unset_status=$?
  # Exit code 5 means the key was never set, which is fine; anything else
  # (other than success) is a real failure. Note: $? must be captured via
  # `||` here, not from a negated `if ! ...` condition, since `!` rewrites
  # $? to 0/1 and would discard git's actual exit code (e.g. 5).
  if [[ $unset_status -ne 0 && $unset_status -ne 5 ]]; then
    echo -e "${RED}Error: failed to unset core.hooksPath (exit ${unset_status}).${NC}" >&2
    exit 1
  elif [[ $unset_status -eq 5 ]]; then
    echo -e "    ${YELLOW}core.hooksPath was not set${NC}"
  else
    echo -e "    ${YELLOW}core.hooksPath unset${NC}"
  fi
}

install_and_move_hook() {
  (
    cd "$REPO_DIR"

    if ! pre-commit install; then
      echo -e "${RED}Error: 'pre-commit install' failed.${NC}" >&2
      exit 1
    fi

    if [[ ! -f .git/hooks/pre-commit ]]; then
      echo -e "${RED}Error: expected .git/hooks/pre-commit to exist after install, but it's missing.${NC}" >&2
      exit 1
    fi

    if ! mkdir -p .githooks; then
      echo -e "${RED}Error: failed to create .githooks directory.${NC}" >&2
      exit 1
    fi

    if ! mv .git/hooks/pre-commit .githooks/pre-commit; then
      echo -e "${RED}Error: failed to move hook into .githooks.${NC}" >&2
      exit 1
    fi
    echo -e "    ${YELLOW}hook installed at .githooks/pre-commit${NC}"
  )
}

reenable_hooks_path() {
  git config --global core.hooksPath .githooks
  echo -e "    ${YELLOW}core.hooksPath set to .githooks${NC}"
}

step "Resolving git repository" resolve_repo
step "Checking for Homebrew" check_homebrew
step "Installing/upgrading pre-commit" install_or_upgrade_precommit
step "Creating/updating .pre-commit-config.yaml" update_precommit_config
step "Creating/updating .ruff.toml" if_python_files update_ruff_toml
step "Creating/updating pyrightconfig.json" if_python_files update_pyright_config
step "Adding .ruff_cache to .gitignore" if_python_files ignore_ruff_cache
step "Unsetting core.hooksPath globally" unset_hooks_path
step "Installing hook into .githooks" install_and_move_hook
step "Re-enabling core.hooksPath globally" reenable_hooks_path

echo ""
echo -e "${GREEN}Done [${STEP_TOTAL}/${STEP_TOTAL}].${NC} pre-commit hook is tracked and active in $(basename "$REPO_DIR")."
