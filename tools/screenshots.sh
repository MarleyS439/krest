#!/usr/bin/env bash
# Regenerates docs/screenshots/*.png (1152x720) from the real KRest window, in
# Breeze Light and Breeze Dark, with the English interface and a neutral sample
# collection. Requests go to a small sample API served on 127.0.0.1 by the
# capture script itself, so no internet access is needed.
# A throwaway HOME is used: your own settings and data are never read or changed.
# Needs: python3 with PySide6/requests/PyYAML, KDE Breeze (style + color schemes),
# dbus-run-session. Optional: ImageMagick (strips metadata).
# Usage: tools/screenshots.sh
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
out="$repo/docs/screenshots"
mkdir -p "$out"

for scheme in BreezeLight BreezeDark; do
  suffix=""; icons=breeze
  if [ "$scheme" = BreezeDark ]; then suffix="-dark"; icons=breeze-dark; fi
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  mkdir -p "$tmp/config" "$tmp/data" "$tmp/cache" "$tmp/runtime"
  chmod 700 "$tmp/runtime"
  {
    cat "/usr/share/color-schemes/$scheme.colors"
    printf '\n[Icons]\nTheme=%s\n' "$icons"
    printf '\n[General]\nColorScheme=%s\nfont=Noto Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1\nfixed=Hack,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1\nsmallestReadableFont=Noto Sans,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1\n' "$scheme"
    printf '\n[KDE]\nwidgetStyle=Breeze\n'
  } > "$tmp/config/kdeglobals"

  env -i HOME="$tmp" PATH="/usr/bin:/bin" USER="${USER:-user}" \
    XDG_CONFIG_HOME="$tmp/config" XDG_DATA_HOME="$tmp/data" XDG_CACHE_HOME="$tmp/cache" XDG_RUNTIME_DIR="$tmp/runtime" \
    XDG_DATA_DIRS="/usr/local/share:/usr/share" \
    LANG=en_US.UTF-8 LANGUAGE=en LC_ALL=en_US.UTF-8 \
    QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME=kde \
    dbus-run-session -- python3 "$repo/tools/screenshot_capture.py" "$out" "$suffix" 2>/dev/null | grep '^saved' || true

  rm -rf "$tmp"
  trap - EXIT
done

if command -v magick >/dev/null 2>&1; then
  for f in "$out"/*.png; do magick "$f" -strip "$f"; done
fi
ls -1 "$out"/*.png
