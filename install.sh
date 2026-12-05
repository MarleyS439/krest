#!/usr/bin/env bash
# KRest installer: installs KRest for the current user under ~/.local.
#
#   curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --uninstall
#   ./install.sh --dry-run          (from a checkout: installs that checkout)
#
# Never uses sudo. If Python modules are missing it prints the exact command
# for your distribution, or (with --venv, or if you agree when asked) installs
# them with pip into a private environment inside the app folder.
# Your collections and environments (~/.local/share/krest) are never removed
# unless you explicitly ask for it when uninstalling.
set -euo pipefail

APP_ID="io.github.marleys439.krest"
REPO="MarleyS439/krest"
REF="${KREST_REF:-main}"
PREFIX="${KREST_PREFIX:-$HOME/.local}"

ACTION="install"
DRY_RUN=0
ASSUME_YES=0
VENV_MODE="auto"   # auto | yes | no
PURGE=0
SOURCE_DIR=""
TMP_DIR=""

# ---------------------------------------------------------------- helpers ----
if [ -t 1 ]; then BOLD=$'\e[1m'; DIM=$'\e[2m'; RED=$'\e[31m'; GREEN=$'\e[32m'; YELLOW=$'\e[33m'; RESET=$'\e[0m'
else BOLD=""; DIM=""; RED=""; GREEN=""; YELLOW=""; RESET=""; fi

say()  { printf '%s\n' "$*"; }
info() { printf '%s==>%s %s\n' "$BOLD" "$RESET" "$*"; }
warn() { printf '%sWarning:%s %s\n' "$YELLOW" "$RESET" "$*" >&2; }
die()  { printf '%sError:%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }

cleanup() { if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then rm -rf -- "$TMP_DIR"; fi; }
trap cleanup EXIT

usage() {
  cat <<EOF
KRest installer

Usage: install.sh [options]

  --dry-run         Show what would be done, change nothing
  -y, --yes         Do not ask for confirmation
  --uninstall       Remove KRest (your data is kept unless you confirm)
  --purge           With --uninstall: also delete your collections and
                    environments in ${XDG_DATA_HOME:-$HOME/.local/share}/krest
  --venv            Install missing Python modules with pip into a private
                    environment (no system changes)
  --no-venv         Never create a private environment
  --prefix DIR      Install under DIR instead of ~/.local
  --source DIR      Install from a local copy of the KRest source
  --ref REF         Branch or tag to download (default: main)
  -h, --help        Show this help

Piped usage: curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | bash -s -- [options]
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    -y|--yes) ASSUME_YES=1 ;;
    --uninstall) ACTION="uninstall" ;;
    --purge) PURGE=1 ;;
    --venv) VENV_MODE="yes" ;;
    --no-venv) VENV_MODE="no" ;;
    --prefix) [ $# -ge 2 ] || die "--prefix needs a directory"; PREFIX="$2"; shift ;;
    --prefix=*) PREFIX="${1#*=}" ;;
    --source) [ $# -ge 2 ] || die "--source needs a directory"; SOURCE_DIR="$2"; shift ;;
    --source=*) SOURCE_DIR="${1#*=}" ;;
    --ref) [ $# -ge 2 ] || die "--ref needs a branch or tag"; REF="$2"; shift ;;
    --ref=*) REF="${1#*=}" ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1 (see --help)" ;;
  esac
  shift
done

case "$PREFIX" in /*) ;; *) die "--prefix must be an absolute path" ;; esac
PREFIX="${PREFIX%/}"
[ -n "$PREFIX" ] || die "Refusing to install into /"

APP_DIR="$PREFIX/lib/krest"
BIN_DIR="$PREFIX/bin"
LAUNCHER="$BIN_DIR/krest"
DESKTOP_FILE="$PREFIX/share/applications/$APP_ID.desktop"
ICON_FILE="$PREFIX/share/icons/hicolor/scalable/apps/$APP_ID.svg"
METAINFO_FILE="$PREFIX/share/metainfo/$APP_ID.metainfo.xml"
LOCALE_DIR="$PREFIX/share/locale"
VENV_DIR="$APP_DIR/venv"
MARKER="$APP_DIR/.krest-install"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
case "$DATA_HOME" in /*) ;; *) DATA_HOME="$HOME/.local/share" ;; esac
USER_DATA_DIR="$DATA_HOME/krest"

# Files and folders of the app itself, inside $APP_DIR (the venv is kept on reinstall).
APP_ITEMS="main.py core ui po data tools LICENSE THIRD-PARTY-NOTICES.md README.md README.pt-BR.md pyproject.toml"

run() {
  if [ "$DRY_RUN" = 1 ]; then
    printf '  %s[dry-run]%s' "$DIM" "$RESET"; printf ' %q' "$@"; printf '\n'
  else
    "$@"
  fi
}

have_tty() { (exec </dev/tty) 2>/dev/null; }

# ask "question" -> 0 for yes. Default is No. Reads from the terminal, so it
# also works when the script itself arrives through a pipe.
ask() {
  local answer=""
  if ! have_tty; then return 1; fi
  printf '%s [y/N] ' "$1" >/dev/tty
  IFS= read -r answer </dev/tty || answer=""
  case "$answer" in y|Y|yes|YES|Yes|s|S|sim|Sim) return 0 ;; *) return 1 ;; esac
}

confirm_or_exit() {
  [ "$DRY_RUN" = 1 ] && return 0
  [ "$ASSUME_YES" = 1 ] && return 0
  if ! have_tty; then
    die "No terminal available to confirm. Rerun with --yes (e.g. curl ... | bash -s -- --yes)."
  fi
  ask "$1" || { say "Cancelled. Nothing was changed."; exit 0; }
}

# Remove a directory only if it is clearly ours.
safe_rm_dir() {
  local dir="$1"
  case "$dir" in ""|"/"|"$HOME"|"$HOME/"|"$PREFIX"|"$PREFIX/") die "Refusing to remove '$dir'" ;; esac
  case "$dir" in */krest|*/krest/venv) ;; *) die "Refusing to remove unexpected path '$dir'" ;; esac
  [ -d "$dir" ] && run rm -rf -- "$dir"
  return 0
}

# ----------------------------------------------------------- distro hints ----
DISTRO_FAMILY="unknown"
detect_distro() {
  local id="" like=""
  if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    id="$(. /etc/os-release && printf '%s' "${ID:-}")"
    # shellcheck disable=SC1091
    like="$(. /etc/os-release && printf '%s' "${ID_LIKE:-}")"
  fi
  case " $id $like " in
    *" arch "*|*" cachyos "*|*" manjaro "*|*" endeavouros "*) DISTRO_FAMILY="arch" ;;
    *" fedora "*|*" rhel "*|*" centos "*) DISTRO_FAMILY="fedora" ;;
    *" opensuse"*|*" suse "*|*" sles "*) DISTRO_FAMILY="suse" ;;
    *" debian "*|*" ubuntu "*|*" neon "*|*" linuxmint "*|*" pop "*) DISTRO_FAMILY="debian" ;;
  esac
}

# package_for <module>
package_for() {
  case "$DISTRO_FAMILY:$1" in
    arch:python) echo python ;;          arch:PySide6) echo pyside6 ;;
    arch:requests) echo python-requests ;; arch:yaml) echo python-yaml ;;
    arch:venv) echo python ;;
    debian:python) echo python3 ;;       debian:PySide6) echo "python3-pyside6.qtwidgets" ;;
    debian:requests) echo python3-requests ;; debian:yaml) echo python3-yaml ;;
    debian:venv) echo python3-venv ;;
    fedora:python) echo python3 ;;       fedora:PySide6) echo python3-pyside6 ;;
    fedora:requests) echo python3-requests ;; fedora:yaml) echo python3-pyyaml ;;
    fedora:venv) echo python3 ;;
    suse:python) echo python3 ;;         suse:PySide6) echo python3-pyside6 ;;
    suse:requests) echo python3-requests ;; suse:yaml) echo python3-PyYAML ;;
    suse:venv) echo python3 ;;
    *) echo "$1" ;;
  esac
}

install_command() {
  local pkgs="$*"
  case "$DISTRO_FAMILY" in
    arch) echo "sudo pacman -S --needed $pkgs" ;;
    debian) echo "sudo apt install $pkgs" ;;
    fedora) echo "sudo dnf install $pkgs" ;;
    suse) echo "sudo zypper install $pkgs" ;;
    *) echo "Install with your package manager: $pkgs (Python 3 modules: PySide6, requests, PyYAML)" ;;
  esac
}

# ------------------------------------------------------------ dependencies ----
PYTHON=""
MISSING_MODULES=""
check_python() {
  PYTHON="$(command -v python3 || true)"
  [ -n "$PYTHON" ] || return 1
  "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null || return 1
}

check_modules() {
  local py="$1" mod
  MISSING_MODULES=""
  for mod in PySide6 requests yaml; do
    local stmt="import $mod"
    [ "$mod" = PySide6 ] && stmt="import PySide6.QtWidgets"
    if ! "$py" -c "$stmt" >/dev/null 2>&1; then
      MISSING_MODULES="$MISSING_MODULES $mod"
    fi
  done
  MISSING_MODULES="${MISSING_MODULES# }"
}

pip_name() { case "$1" in yaml) echo PyYAML ;; *) echo "$1" ;; esac; }

# ------------------------------------------------------------------ source ----
find_local_source() {
  local self="${BASH_SOURCE[0]:-}" dir
  if [ -n "$SOURCE_DIR" ]; then
    SOURCE_DIR="$(cd "$SOURCE_DIR" && pwd)" || die "Source folder not found"
    return 0
  fi
  if [ -n "$self" ] && [ -f "$self" ]; then
    dir="$(cd "$(dirname "$self")" && pwd)"
    if [ -f "$dir/main.py" ] && [ -d "$dir/core" ] && [ -d "$dir/ui" ]; then
      SOURCE_DIR="$dir"
    fi
  fi
}

download_source() {
  local url="https://github.com/$REPO/archive/$REF.tar.gz"
  TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/krest-install.XXXXXX")"
  info "Downloading $url"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$TMP_DIR/krest.tar.gz" || die "Download failed: $url"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$TMP_DIR/krest.tar.gz" "$url" || die "Download failed: $url"
  else
    die "curl or wget is needed to download KRest"
  fi
  tar -xzf "$TMP_DIR/krest.tar.gz" -C "$TMP_DIR" || die "Could not extract the download"
  SOURCE_DIR="$(find "$TMP_DIR" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  [ -n "$SOURCE_DIR" ] || die "Unexpected archive layout"
}

validate_source() {
  local f
  for f in main.py core/i18n.py ui/main_window.py po data/"$APP_ID".desktop data/"$APP_ID".svg \
           data/"$APP_ID".metainfo.xml tools/compile_translations.py LICENSE; do
    [ -e "$SOURCE_DIR/$f" ] || die "Not a KRest source folder (missing $f): $SOURCE_DIR"
  done
}

source_version() {
  sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SOURCE_DIR/core/__init__.py" 2>/dev/null | head -n 1
}

# ----------------------------------------------------------------- install ----
do_install() {
  detect_distro
  find_local_source
  local from_desc
  if [ -n "$SOURCE_DIR" ]; then
    from_desc="local folder $SOURCE_DIR"
  elif [ "$DRY_RUN" = 1 ]; then
    from_desc="https://github.com/$REPO/archive/$REF.tar.gz (not downloaded in a dry run)"
  else
    download_source
    from_desc="https://github.com/$REPO ($REF)"
  fi
  [ -n "$SOURCE_DIR" ] && validate_source
  local version="${SOURCE_DIR:+$(source_version)}"

  # Dependencies
  local use_venv=0 py_for_app="" missing_pkgs="" m
  if ! check_python; then
    say ""
    warn "Python 3.9 or newer was not found."
    say "Install it, then run this installer again:"
    say "  $(install_command "$(package_for python)")"
    exit 1
  fi
  if [ -x "$VENV_DIR/bin/python3" ] && [ "$VENV_MODE" != "no" ]; then
    use_venv=1   # keep using the private environment of a previous install
    check_modules "$VENV_DIR/bin/python3"
  else
    check_modules "$PYTHON"
  fi
  if [ -n "$MISSING_MODULES" ] && [ "$use_venv" = 0 ]; then
    for m in $MISSING_MODULES; do missing_pkgs="$missing_pkgs $(package_for "$m")"; done
    missing_pkgs="${missing_pkgs# }"
    say ""
    warn "Missing Python modules: $MISSING_MODULES"
    say "Recommended (native look, kept up to date by your system):"
    say "  $(install_command "$missing_pkgs")"
    case "$VENV_MODE" in
      yes)
        say "Using a private environment with pip instead (--venv)."
        use_venv=1 ;;
      no)
        say "Then run this installer again."
        exit 1 ;;
      auto)
        if [ "$DRY_RUN" = 1 ]; then
          say "Then run this installer again, or use --venv to install them with pip into $VENV_DIR."
          say "The rest of this dry run assumes --venv."
          use_venv=1
        elif [ "$ASSUME_YES" = 1 ] || ! have_tty; then
          say "Then run this installer again, or rerun with --venv to install them with pip into"
          say "$VENV_DIR (no system changes)."
          exit 1
        elif ask "Install the missing modules with pip into a private environment ($VENV_DIR) instead?"; then
          use_venv=1
        else
          say "Then run this installer again."
          exit 1
        fi ;;
    esac
  elif [ "$VENV_MODE" = "yes" ]; then
    use_venv=1
  fi
  if [ "$use_venv" = 1 ]; then
    py_for_app="$VENV_DIR/bin/python3"
    if ! "$PYTHON" -c 'import venv, ensurepip' >/dev/null 2>&1; then
      warn "Python's venv module is not available."
      say "  $(install_command "$(package_for venv)")"
      [ "$DRY_RUN" = 1 ] || exit 1
    fi
  else
    py_for_app="$PYTHON"
  fi

  # Plan
  say ""
  info "KRest ${version:+$version }will be installed from $from_desc"
  say "  App files      $APP_DIR"
  say "  Launcher       $LAUNCHER"
  say "  Menu entry     $DESKTOP_FILE"
  say "  Icon           $ICON_FILE"
  say "  AppStream      $METAINFO_FILE"
  say "  Translations   $LOCALE_DIR/<lang>/LC_MESSAGES/krest.mo"
  if [ "$use_venv" = 1 ]; then
    say "  Python         private environment $VENV_DIR (pip:${MISSING_MODULES:+ $(for m in $MISSING_MODULES; do printf '%s ' "$(pip_name "$m")"; done)}${MISSING_MODULES:- nothing to install})"
  else
    say "  Python         $PYTHON (system packages)"
  fi
  say "  Your data      $USER_DATA_DIR (not touched)"
  [ -f "$MARKER" ] && say "  ${DIM}An existing installation will be updated in place.${RESET}"
  say ""
  confirm_or_exit "Continue?"

  # App files (only our own items are replaced; a previous venv is kept)
  info "Copying app files"
  run mkdir -p "$APP_DIR"
  local item
  for item in $APP_ITEMS; do
    if [ -e "$APP_DIR/$item" ]; then run rm -rf -- "${APP_DIR:?}/$item"; fi
    if [ -n "$SOURCE_DIR" ] && [ -e "$SOURCE_DIR/$item" ]; then
      run cp -R -- "$SOURCE_DIR/$item" "$APP_DIR/$item"
    elif [ -z "$SOURCE_DIR" ]; then
      run cp -R -- "<download>/$item" "$APP_DIR/$item"
    fi
  done
  run find "$APP_DIR" -name __pycache__ -type d -prune -exec rm -rf {} +
  if [ "$DRY_RUN" = 1 ]; then
    say "  ${DIM}[dry-run]${RESET} write $MARKER"
  else
    printf 'KRest %s\ninstalled by install.sh\n' "${version:-?}" > "$MARKER"
  fi

  # Private environment
  if [ "$use_venv" = 1 ]; then
    if [ ! -x "$VENV_DIR/bin/python3" ]; then
      info "Creating private Python environment"
      run "$PYTHON" -m venv --system-site-packages "$VENV_DIR"
    fi
    local to_install=""
    if [ "$DRY_RUN" = 1 ] && [ ! -x "$VENV_DIR/bin/python3" ]; then
      for m in $MISSING_MODULES; do to_install="$to_install $(pip_name "$m")"; done
    else
      check_modules "$py_for_app"
      for m in $MISSING_MODULES; do to_install="$to_install $(pip_name "$m")"; done
    fi
    if [ -n "${to_install# }" ]; then
      info "Installing with pip:$to_install"
      # shellcheck disable=SC2086
      run "$py_for_app" -m pip install --disable-pip-version-check --quiet $to_install
    fi
    if [ "$DRY_RUN" = 0 ]; then
      check_modules "$py_for_app"
      [ -z "$MISSING_MODULES" ] || die "Still missing after pip: $MISSING_MODULES"
    fi
  fi

  # Translations
  info "Compiling translations"
  run "$PYTHON" "$APP_DIR/tools/compile_translations.py" "$LOCALE_DIR"

  # Launcher
  info "Creating launcher"
  run mkdir -p "$BIN_DIR"
  if [ "$DRY_RUN" = 1 ]; then
    say "  ${DIM}[dry-run]${RESET} write $LAUNCHER (runs $py_for_app $APP_DIR/main.py)"
  else
    {
      printf '#!/bin/sh\n# KRest launcher (installed by install.sh)\n'
      printf 'KREST_LOCALEDIR=%q\nexport KREST_LOCALEDIR\n' "$LOCALE_DIR"
      printf 'exec %q %q "$@"\n' "$py_for_app" "$APP_DIR/main.py"
    } > "$LAUNCHER"
    chmod 0755 "$LAUNCHER"
  fi

  # Desktop integration
  info "Adding menu entry, icon and AppStream metadata"
  run mkdir -p "$(dirname "$DESKTOP_FILE")" "$(dirname "$ICON_FILE")" "$(dirname "$METAINFO_FILE")"
  local exec_line="$LAUNCHER"
  case "$exec_line" in *" "*) exec_line="\"$exec_line\"" ;; esac
  if [ "$DRY_RUN" = 1 ]; then
    say "  ${DIM}[dry-run]${RESET} write $DESKTOP_FILE (Exec=$exec_line)"
  else
    sed "s|^Exec=.*|Exec=$exec_line|" "$APP_DIR/data/$APP_ID.desktop" > "$DESKTOP_FILE"
  fi
  run cp -- "$APP_DIR/data/$APP_ID.svg" "$ICON_FILE"
  run cp -- "$APP_DIR/data/$APP_ID.metainfo.xml" "$METAINFO_FILE"
  refresh_caches

  say ""
  if [ "$DRY_RUN" = 1 ]; then
    info "Dry run finished. Nothing was changed."
  else
    info "${GREEN}KRest ${version:+$version }is installed.${RESET} Open it from the application menu or run: krest"
    case ":$PATH:" in *":$BIN_DIR:"*) ;; *) warn "$BIN_DIR is not in your PATH; the menu entry works anyway." ;; esac
    say "Uninstall: curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | bash -s -- --uninstall"
  fi
}

refresh_caches() {
  if command -v update-desktop-database >/dev/null 2>&1; then
    run update-desktop-database -q "$(dirname "$DESKTOP_FILE")" || true
  fi
  if command -v gtk-update-icon-cache >/dev/null 2>&1 && [ -f "$PREFIX/share/icons/hicolor/index.theme" ]; then
    run gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" || true
  fi
  if command -v kbuildsycoca6 >/dev/null 2>&1 && [ "$PREFIX" = "$HOME/.local" ]; then
    if [ "$DRY_RUN" = 1 ]; then run kbuildsycoca6; else kbuildsycoca6 >/dev/null 2>&1 || true; fi
  fi
}

# --------------------------------------------------------------- uninstall ----
do_uninstall() {
  local found=0 f mo
  local files="$LAUNCHER $DESKTOP_FILE $ICON_FILE $METAINFO_FILE"
  say ""
  info "KRest will be removed from $PREFIX"
  if [ -d "$APP_DIR" ]; then say "  App files      $APP_DIR"; found=1; fi
  for f in $files; do
    if [ -e "$f" ]; then say "  File           $f"; found=1; fi
  done
  for mo in "$LOCALE_DIR"/*/LC_MESSAGES/krest.mo; do
    if [ -e "$mo" ]; then say "  Translation    $mo"; found=1; fi
  done

  local delete_data=0
  if [ -d "$USER_DATA_DIR" ]; then
    if [ "$PURGE" = 1 ]; then
      say "  ${RED}Your data      $USER_DATA_DIR (collections, environments, tokens) WILL BE DELETED${RESET}"
      delete_data=1
    else
      say "  Your data      $USER_DATA_DIR (kept)"
    fi
  fi
  if [ "$found" = 0 ] && [ "$delete_data" = 0 ]; then
    say "KRest does not seem to be installed under $PREFIX. Nothing to do."
    return 0
  fi
  if [ -d "$APP_DIR" ] && [ ! -f "$MARKER" ] && [ ! -f "$APP_DIR/core/i18n.py" ]; then
    die "$APP_DIR does not look like a KRest installation; not touching it."
  fi
  if [ -e "$LAUNCHER" ] && ! grep -q "KRest launcher" "$LAUNCHER" 2>/dev/null; then
    die "$LAUNCHER was not created by this installer; not touching it."
  fi
  say ""
  confirm_or_exit "Remove KRest?"

  [ -d "$APP_DIR" ] && safe_rm_dir "$APP_DIR"
  for f in $files; do [ -e "$f" ] && run rm -f -- "$f"; done
  for mo in "$LOCALE_DIR"/*/LC_MESSAGES/krest.mo; do [ -e "$mo" ] && run rm -f -- "$mo"; done

  if [ -d "$USER_DATA_DIR" ]; then
    if [ "$delete_data" = 0 ] && [ "$ASSUME_YES" = 0 ] && [ "$DRY_RUN" = 0 ] && have_tty; then
      if ask "Also delete your collections and environments in $USER_DATA_DIR? This cannot be undone."; then
        delete_data=1
      fi
    elif [ "$delete_data" = 1 ] && [ "$ASSUME_YES" = 0 ] && [ "$DRY_RUN" = 0 ]; then
      ask "Really delete $USER_DATA_DIR? This cannot be undone." || delete_data=0
    fi
    if [ "$delete_data" = 1 ]; then
      safe_rm_dir "$USER_DATA_DIR"
    else
      say "Your data was kept in $USER_DATA_DIR."
    fi
  fi
  refresh_caches
  if [ "$DRY_RUN" = 1 ]; then info "Dry run finished. Nothing was changed."; else info "KRest was removed."; fi
}

case "$ACTION" in
  install) do_install ;;
  uninstall) do_uninstall ;;
esac
