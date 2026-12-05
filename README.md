<div align="center">
  <img src="data/io.github.marleys439.krest.svg" width="96" height="96" alt="KRest icon" />
  <h1>KRest</h1>
  <p><strong>A native HTTP/REST API client for KDE Plasma</strong></p>
  <p>
    <img src="https://img.shields.io/badge/version-1.0.0-1D99F3.svg" alt="Version 1.0.0" />
    <img src="https://img.shields.io/badge/Desktop-KDE%20Plasma%206-1D99F3.svg" alt="KDE Plasma 6" />
    <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB.svg" alt="Python 3.9+" />
    <img src="https://img.shields.io/badge/Qt-PySide6-41CD52.svg" alt="PySide6" />
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Proprietary%2C%20free%20to%20use-lightgrey.svg" alt="License: proprietary, free to use" /></a>
  </p>
  <p>
    <a href="https://marleys439.github.io/krest/"><strong>Website</strong></a> ·
    <a href="https://marleys439.github.io/">More apps</a> ·
    <a href="#install"><strong>Install</strong></a> ·
    <a href="README.pt-BR.md">Português (Brasil)</a>
  </p>
</div>

---

**KRest** is a lightweight API client for **KDE Plasma** (**Python / PySide6 / Breeze**). Organize requests in collections, switch between environments, reuse values with `{{variables}}`, and import or export Bruno, Postman and OpenAPI collections. It uses your Plasma theme, icons and fonts, in Breeze Light and Breeze Dark.

KRest is inspired by the usability of [Bruno](https://www.usebruno.com/). It is an independent project, not affiliated with or endorsed by Bruno.

The interface is available in **English** and **Brazilian Portuguese** and follows the system language.

## Screenshots

<p align="center">
  <img src="docs/screenshots/main.png" width="49%" alt="A GET request and its JSON response" />
  <img src="docs/screenshots/body-dark.png" width="49%" alt="A POST request with a JSON body, in Breeze Dark" />
  <img src="docs/screenshots/environments.png" width="49%" alt="Environments and variables" />
  <img src="docs/screenshots/main-dark.png" width="49%" alt="The main window in Breeze Dark" />
</p>

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash
```

The installer works for the current user only and never uses `sudo`. It shows what it is going to do and asks before changing anything. It installs:

* the app in `~/.local/lib/krest` and the `krest` command in `~/.local/bin`;
* the menu entry, icon and AppStream metadata in `~/.local/share`;
* the compiled translations in `~/.local/share/locale`.

Running it again updates an existing installation. Options (add them after `bash -s --` when piping):

| Option | What it does |
| --- | --- |
| `--dry-run` | Show every step without changing anything |
| `--yes` | Do not ask for confirmation |
| `--venv` | Install missing Python modules with pip into a private environment inside `~/.local/lib/krest` |
| `--uninstall` | Remove KRest; your collections and environments are kept unless you confirm their removal |
| `--uninstall --purge` | Also delete your data in `~/.local/share/krest` |
| `--prefix DIR` | Install under `DIR` instead of `~/.local` |

```bash
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --dry-run
curl -fsSL https://raw.githubusercontent.com/MarleyS439/krest/main/install.sh | bash -s -- --uninstall
```

### Requirements

Python 3.9 or newer with **PySide6**, **requests** and **PyYAML**. If something is missing, the installer prints the exact command for your distribution:

| Distribution | Command |
| --- | --- |
| Arch Linux, CachyOS, EndeavourOS, Manjaro | `sudo pacman -S --needed pyside6 python-requests python-yaml` |
| Debian, Ubuntu, KDE neon | `sudo apt install python3-pyside6.qtwidgets python3-requests python3-yaml` |
| Fedora | `sudo dnf install python3-pyside6 python3-requests python3-pyyaml` |
| openSUSE | `sudo zypper install python3-pyside6 python3-requests python3-PyYAML` |

The system packages are recommended: they use your system's Qt, so KRest gets the Breeze style and Plasma integration. With `--venv`, modules that are already installed on the system are still used and only the missing ones come from pip; a PySide6 installed from pip brings its own Qt and looks less native.

## Features

1. **Requests**
   * Methods `GET`, `POST`, `PUT`, `DELETE`, `PATCH`, `HEAD` and `OPTIONS`.
   * Query parameters in a table that stays in sync with the URL; each row can be turned on or off.
   * Headers, with presets for JSON, Bearer token, form URL-encoding and CORS.
   * Body: none, JSON (with syntax highlighting, validation and **Format JSON**), form (`key=value` lines, sent URL-encoded) or raw text.
   * Authentication: Bearer token, Basic auth or API key (sent as a header or a query parameter).
   * Per-request timeout (1 to 300 s) and a **Verify SSL** switch for self-signed certificates.
   * Requests run in the background; a running request can be cancelled.
2. **Responses**
   * Status, time and size at a glance.
   * Body with pretty-printed, highlighted JSON, search (`Ctrl+F`), line wrapping and copy.
   * Response headers, cookies, and a **Raw / Diagnostics** tab with the final URL and the headers that were actually sent.
   * The response panel can be expanded to the whole window (`Ctrl+Shift+R`).
3. **Collections**
   * Collections with nested folders in a sidebar with method badges and a filter (by name or method).
   * Right-click to add, duplicate, rename, delete or export.
   * Side-by-side or stacked layout (`Ctrl+L`); the sidebar can be hidden (`Ctrl+B`).

### Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| `Ctrl+N` / `Ctrl+Shift+N` | New request / new collection |
| `Enter` in the URL field | Send the request |
| `Ctrl+E` | Manage environments |
| `Ctrl+I` / `Ctrl+Shift+E` | Import / export collections |
| `Ctrl+S` | Save all |
| `Ctrl+F` | Find in the response body |
| `Ctrl+L` / `Ctrl+B` / `Ctrl+Shift+R` | Switch layout / show or hide collections / expand the response |

## Usage

### Environments and variables

Open **Environments → Manage Environments…** (`Ctrl+E`) to create environments such as *Local*, *Staging* and *Production*, each with its own variables. Pick the active one in the toolbar.

Write `{{name}}` anywhere in the URL, query parameters, headers (names and values), authentication fields or body, and KRest replaces it with the value from the active environment when the request is sent. Names may contain letters, digits, `_`, `-` and `.`. Variables that are turned off or not defined are sent as written, so a missing variable is easy to spot in the **Raw / Diagnostics** tab.

```text
GET {{baseUrl}}/users?page=1
Authorization: Bearer {{token}}
```

### Import and export

**File → Import Collection…** (`Ctrl+I`) detects the format automatically:

| Format | Import | Export |
| --- | --- | --- |
| Bruno collection folder as `.zip` (`.bru` or YAML files, including `environments/`) | Yes | Yes, with environments |
| Single Bruno request (`.bru`) | Yes | No |
| Bruno / OpenCollection YAML | Yes | Yes |
| Postman Collection v2.0 / v2.1 (`.json`) | Yes; collection variables become an environment | Yes (v2.1) |
| OpenAPI 3.x / Swagger 2.0 (`.json`, `.yaml`) | Yes; the server URL becomes a `baseUrl` environment, example bodies are built from schemas, security schemes become auth with `{{token}}` / `{{apiKey}}` | Yes (OpenAPI 3.0, YAML or JSON) |
| KRest JSON | Yes | Yes |

Imported collections and environments are added to the ones you already have. **File → Export Collections…** (`Ctrl+Shift+E`) exports everything; right-click a collection to export only that one.

## Privacy and security

* KRest has no account, no telemetry and no update check. It only connects to the addresses of the requests you send.
* Your data is stored as plain JSON in `$XDG_DATA_HOME/krest` (usually `~/.local/share/krest`): `collections.json`, `environments.json` and `session.json`. The folder is created readable only by you (`0700`) and the files are written with mode `0600`.
* **Secrets are not encrypted.** Tokens, passwords and API keys typed into environments or authentication fields are saved as they are. Prefer keeping them in environment variables (`{{token}}`) rather than in each request, and protect your home folder (for example with disk encryption).
* **Exports include secrets.** Authentication fields are exported in every format, and the Bruno ZIP export also contains all environment values. Check an export before sharing it.
* SSL certificates are verified by default. Turn off **Verify SSL** only for servers you trust.
* Uninstalling keeps your data unless you explicitly confirm its removal.

## Build and development

```bash
git clone https://github.com/MarleyS439/krest.git
cd krest
python3 main.py                  # run from the source tree
python3 -m unittest              # run the tests
./install.sh --dry-run           # see what installing this checkout would do
```

The license allows running the official, unmodified source code for your own use.

* **Translations:** English is the source language. Mark user-visible strings with `_()` from `core/i18n.py`, then run `python3 tools/update_po.py` to refresh `po/krest.pot` and `po/pt_BR.po`, and fill in the new strings. `tools/compile_translations.py` builds the `.mo` files (pure Python, run by the installer); from a source checkout, KRest reads `po/*.po` directly. The language follows `LANGUAGE`, `LC_ALL`, `LC_MESSAGES` and `LANG`; try `LANG=pt_BR.UTF-8 python3 main.py`. The tests check that every string has a Brazilian Portuguese translation.
* **Screenshots:** `tools/screenshots.sh` regenerates `docs/screenshots/` from the real window, offscreen, in Breeze Light and Breeze Dark, with a throwaway home folder and a sample API served on `127.0.0.1`.
* **Desktop files:** `data/io.github.marleys439.krest.desktop` and `data/io.github.marleys439.krest.metainfo.xml` (check them with `desktop-file-validate` and `appstreamcli validate --no-net`).

## License

Copyright © 2026 MarleyS439. All rights reserved.

KRest is **proprietary software**. Anyone, including companies, may download it and install and use it for free, on any number of computers. Redistributing it (including on the AUR, Flathub or app stores), selling it, modifying it, creating derivative versions or reusing the code in other projects is **not** allowed without written permission. The source code is public for reference and security review only. See [LICENSE](LICENSE) for the full terms; to ask for other permissions, open an issue.

Third-party components used by KRest (Qt, PySide6, requests, PyYAML) remain under their own licenses. See [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Bruno, Postman and OpenAPI are trademarks of their respective owners and are mentioned only to describe compatibility.
