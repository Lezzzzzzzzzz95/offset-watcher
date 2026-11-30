#!/usr/bin/env python3
"""Offset Watcher - monitor game offset providers and post updates to Discord.

Webhooks can be supplied either as environment variables (GitHub Actions) or
in a local config.json file (when running this script on your own machine).
Environment variables take precedence over config.json.
"""

import argparse
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "state.json"
DEFAULT_CONFIG_FILE = BASE_DIR / "config.json"
DOTENV_FILE = BASE_DIR / ".env"

# Local config key -> GitHub Actions secret / environment variable name.
WEBHOOK_ENV_NAMES = {
    "announcements": "WEBHOOK_ANUNCIOS",
    "fortnite": "WEBHOOK_FORTNITE",
    "rust": "WEBHOOK_RUST",
    "fivem": "WEBHOOK_FIVEM",
    "cs2": "WEBHOOK_CS2",
    "roblox": "WEBHOOK_ROBLOX",
    "robrun": "WEBHOOK_ROBRUN",
    "retrac": "WEBHOOK_RETRAC",
    "valorant": "WEBHOOK_VALORANT",
    "r6": "WEBHOOK_R6",
}

GAMES = [
    {"slug": "fortnite", "label": "Fortnite", "color": 0x00D4FF, "webhook": "fortnite"},
    {"slug": "rust", "label": "Rust", "color": 0xCE422B, "webhook": "rust"},
    {"slug": "fivem", "label": "FiveM", "color": 0xF5A623, "webhook": "fivem"},
    {"slug": "cs2", "label": "CS2", "color": 0xF0A500, "webhook": "cs2"},
    {"slug": "roblox", "label": "Roblox", "color": 0xFF0000, "webhook": "roblox"},
]

OSHE_GAMES = [
    # --- 5 shared games ---
    {"slug": "fortnite", "alt_slugs": [], "label": "Fortnite", "engine": "Unreal Engine 5",
     "hpp_files": ["offsets.hpp", "Offsets.hpp"], "color": 0x00D4FF, "webhook": "fortnite"},
    {"slug": "rust", "alt_slugs": [], "label": "Rust", "engine": "Unity IL2CPP",
     "hpp_files": ["offsets.hpp", "Offsets.hpp"], "color": 0xCE422B, "webhook": "rust"},
    {"slug": "fivem", "alt_slugs": [], "label": "FiveM", "engine": "GTA V (RAGE)",
     "hpp_files": ["offsets.hpp", "Offsets.hpp"], "color": 0xF5A623, "webhook": "fivem"},
    {"slug": "cs2", "alt_slugs": [], "label": "CS2", "engine": "Source 2",
     "hpp_files": ["client_dll.hpp", "offsets.hpp", "Offsets.hpp"], "color": 0xF0A500, "webhook": "cs2"},
    {"slug": "roblox", "alt_slugs": [], "label": "Roblox", "engine": "Roblox Engine / Luau",
     "hpp_files": ["offsets.hpp", "Offsets.hpp"], "color": 0xFF0000, "webhook": "roblox"},
    # --- 3 KittyHook-exclusive games ---
    {"slug": "robrun", "alt_slugs": ["rob-run"], "label": "Rob Run", "engine": "Kefir IL2CPP",
     "hpp_files": ["offsets.hpp", "Offsets.hpp"], "color": 0x9B59B6, "webhook": "robrun"},
    {"slug": "retrac", "alt_slugs": [], "label": "Retrac", "engine": "Unreal Engine",
     "hpp_files": ["Offsets.hpp", "offsets.hpp"], "color": 0x2ECC71, "webhook": "retrac"},
    {"slug": "valorant", "alt_slugs": [], "label": "Valorant", "engine": "Unreal Engine 4.27 (VGK)",
     "hpp_files": ["Offsets.hpp", "offsets.hpp"], "color": 0xFF4655, "webhook": "valorant"},
]

XEROZIFY_GAMES = [
    {"slug": "rust", "label": "Rust", "color": 0xCE422B, "webhook": "rust"},
    {"slug": "r6", "label": "Rainbow Six Siege", "color": 0x3498DB, "webhook": "r6"},
    {"slug": "fivem", "label": "FiveM", "color": 0xF5A623, "webhook": "fivem"},
    {"slug": "valorant", "label": "Valorant", "color": 0xFF4655, "webhook": "valorant"},
]

CHEATOFFSETS_URL = "https://www.cheatoffsets.com/api"
OSHE_URL = "https://offsets.kittyhook.vip"
XEROZIFY_URL = "https://xerozify.xyz/api/offsets/games"

CODE_MARKERS = ("0x", "0X", "constexpr", "#define", "uintptr_t", "inline", "namespace", "class ", "struct ")


# --------------------------------------------------------------------------- #
# Configuration / state helpers
# --------------------------------------------------------------------------- #

def load_dotenv_values(path):
    """Minimal .env parser: KEY=VALUE lines, # comments, optional quotes."""
    values = {}
    if not path.exists():
        return values
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip('"').strip("'")
            values[key.strip()] = value
    except Exception as exc:
        print(f"[env] Could not read {path.name}: {exc}")
    return values


def load_webhooks(config_path):
    """Load webhook URLs from env vars, .env, and/or config.json (in that order)."""
    local = {}
    if config_path.exists():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                local = loaded
        except Exception as exc:
            print(f"[config] Could not read {config_path.name}: {exc}")
    dotenv = load_dotenv_values(DOTENV_FILE)

    webhooks = {}
    for key, env_name in WEBHOOK_ENV_NAMES.items():
        value = os.environ.get(env_name, "").strip()
        if not value:
            value = str(dotenv.get(env_name, dotenv.get(key, "")) or "").strip()
        if not value:
            value = str(local.get(key, local.get(env_name, "")) or "").strip()
        # Ignore placeholders and anything that is not a webhook URL.
        webhooks[key] = value if value.startswith(("http://", "https://")) else ""
    return webhooks


def load_state():
    try:
        if STATE_FILE.exists():
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[state] Could not read state.json: {exc}")
    return {}


def save_state(state):
    """Write state atomically so a crash mid-write cannot corrupt it."""
    tmp = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def post_discord(webhook, payload, files=None, session=None):
    """Post to a Discord webhook. Returns True only on a 2xx response."""
    client = session or requests
    try:
        if files:
            response = client.post(
                webhook,
                data={"payload_json": json.dumps(payload)},
                files=files,
                timeout=20,
            )
        else:
            response = client.post(webhook, json=payload, timeout=20)
        if 200 <= response.status_code < 300:
            return True
        print(f"  [discord] HTTP {response.status_code}: {response.text[:300]}")
        return False
    except Exception as exc:
        print(f"  [discord] Request failed: {exc}")
        return False


def safe_filename(value):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(value)).strip()[:100]


# --------------------------------------------------------------------------- #
# Payload parsing helpers
# --------------------------------------------------------------------------- #

def has_valid_offsets(offsets_dict):
    if not offsets_dict or not isinstance(offsets_dict, dict):
        return False
    for val in offsets_dict.values():
        if isinstance(val, str) and (val.startswith("0x") or val.startswith("0X")):
            return True
        if isinstance(val, int) and val > 0:
            return True
        if isinstance(val, dict) and has_valid_offsets(val):
            return True
    return False


def has_code_content(text):
    return bool(text) and any(marker in text for marker in CODE_MARKERS)


def extract_cpp_from_markdown(md_text):
    if not md_text:
        return ""
    blocks = re.findall(r"```(?:cpp|c\+\+|c|hpp|h)?\s*\n(.*?)```", md_text, re.DOTALL | re.IGNORECASE)
    if blocks:
        return "\n\n// ==========================================\n\n".join(b.strip() for b in blocks)
    return md_text.strip()


def extract_xerozify_payload(data):
    """Return (content, extension, mime) for a Xerozify API response."""
    for key in ("offsets_flat", "offsets", "data", "dump"):
        candidate = data.get(key)
        if isinstance(candidate, dict) and has_valid_offsets(candidate):
            return json.dumps(candidate, indent=2), "json", "application/json"

    for key in ("hpp", "header", "raw", "content", "code", "markdown", "text"):
        candidate = data.get(key)
        if isinstance(candidate, str) and candidate.strip():
            extracted = extract_cpp_from_markdown(candidate)
            if has_code_content(extracted):
                return extracted, "hpp", "text/plain"

    for key, val in data.items():
        if isinstance(val, dict) and has_valid_offsets(val):
            return json.dumps(val, indent=2), "json", "application/json"
        if isinstance(val, str) and has_code_content(val):
            return extract_cpp_from_markdown(val), "hpp", "text/plain"

    # Nothing useful (e.g. a "pending" game): send an honest JSON dump.
    return json.dumps(data, indent=2), "json", "application/json"


# --------------------------------------------------------------------------- #
# Main scan
# --------------------------------------------------------------------------- #

def run_scan(webhooks, dry_run=False):
    state = load_state()
    updated_summary = []
    search_time = datetime.now(timezone.utc).strftime("%H:%M:%S UTC (%Y-%m-%d)")
    session = requests.Session()
    session.headers.update({"User-Agent": "offset-watcher/1.0"})

    def announce_update(game, payload, files, state_key, value, summary):
        hook = webhooks.get(game["webhook"], "")
        attachment = files["file"][0] if files else "(no attachment)"
        if dry_run:
            print(f"  [dry-run] Would post {summary} -> {attachment}")
            return
        if not hook:
            print(f"  [skip] No webhook for {game['label']} — set "
                  f"{WEBHOOK_ENV_NAMES[game['webhook']]} in config.json")
            return
        if post_discord(hook, payload, files=files, session=session):
            state[state_key] = value
            updated_summary.append(summary)
            print(f"  [posted] {game['label']} -> {attachment}")
        else:
            print(f"  [failed] {game['label']} — state not advanced, will retry next scan")

    # 1. cheatoffsets.com
    for game in GAMES:
        slug = game["slug"]
        try:
            response = session.get(f"{CHEATOFFSETS_URL}/games/{slug}/current", timeout=15)
            if response.status_code != 200:
                print(f"[{slug}] HTTP {response.status_code}")
                continue

            data = response.json()
            current_id = str(data.get("id"))
            version = data.get("version", "Unknown")
            label = data.get("label", "")

            if state.get(slug) == current_id:
                print(f"[{slug}] No changes.")
                continue

            print(f"[{slug}] New update detected: Build {current_id}")
            embed = {
                "title": f"{game['label']} offsets updated",
                "description": f"**Version:** `{version}`\n**Note:** {label if label else 'No notes'}",
                "url": f"https://www.cheatoffsets.com/games/{slug}",
                "color": game["color"],
                "footer": {"text": "cheatoffsets.com"},
                "timestamp": data.get("updated_at"),
            }
            payload = {"content": "@Offsets", "embeds": [embed]}

            offsets_data = data.get("offsets", {})
            if has_valid_offsets(offsets_data):
                content_str = json.dumps(offsets_data, indent=2)
                filename = safe_filename(f"{slug}_offsets_{version}.json")
                mime_type = "application/json"
            else:
                cpp_code = extract_cpp_from_markdown(data.get("markdown", ""))
                content_str = cpp_code if has_code_content(cpp_code) else json.dumps(data, indent=2)
                filename = safe_filename(f"{slug}_offsets_{version}.hpp")
                mime_type = "text/plain"

            announce_update(
                game, payload, {"file": (filename, content_str, mime_type)},
                slug, current_id, f"**{game['label']}** (`cheatoffsets.com` · `{version}`)",
            )
        except Exception as exc:
            print(f"[{slug}] Error: {exc}")

    # 2. offsets.kittyhook.vip
    for game in OSHE_GAMES:
        slug = game["slug"]
        state_key = f"oshe_{slug}"
        try:
            meta_response = None
            actual_slug = slug
            for candidate in [slug] + game.get("alt_slugs", []):
                response = session.get(f"{OSHE_URL}/api/{candidate}/latest", timeout=15)
                if response.status_code == 200:
                    meta_response = response
                    actual_slug = candidate
                    break

            if not meta_response:
                print(f"[kittyhook:{slug}] Could not fetch /latest")
                continue

            meta = meta_response.json()
            build_id = str(
                meta.get("build") or meta.get("sha256") or meta.get("version")
                or meta.get("updated_at") or "unknown"
            )

            if state.get(state_key) == build_id:
                print(f"[kittyhook:{slug}] No changes.")
                continue

            print(f"[kittyhook:{slug}] New update detected: Build {build_id}")
            content_str = None
            filename = None
            mime_type = "text/plain"
            used_url = f"{OSHE_URL}/games/{actual_slug}/offsets.json"

            for hpp_name in game.get("hpp_files", ["offsets.hpp"]):
                hpp_response = session.get(f"{OSHE_URL}/games/{actual_slug}/{hpp_name}", timeout=15)
                if hpp_response.status_code == 200 and hpp_response.text.strip():
                    content_str = hpp_response.text
                    filename = safe_filename(f"{slug}_kittyhook_{build_id}.hpp")
                    used_url = f"{OSHE_URL}/games/{actual_slug}/{hpp_name}"
                    break

            if not content_str:
                json_response = session.get(f"{OSHE_URL}/games/{actual_slug}/offsets.json", timeout=15)
                content_str = json_response.text
                filename = safe_filename(f"{slug}_kittyhook_{build_id}.json")
                mime_type = "application/json"

            embed = {
                "title": f"{game['label']} offsets updated",
                "description": f"**Build:** `{build_id}`\n**Engine:** {game['engine']}",
                "url": used_url,
                "color": game["color"],
                "footer": {"text": "offsets.kittyhook.vip"},
            }
            payload = {"content": "@Offsets", "embeds": [embed]}

            announce_update(
                game, payload, {"file": (filename, content_str, mime_type)},
                state_key, build_id, f"**{game['label']}** (`offsets.kittyhook.vip` · `{build_id}`)",
            )
        except Exception as exc:
            print(f"[kittyhook:{slug}] Error: {exc}")

    # 3. xerozify.xyz
    for game in XEROZIFY_GAMES:
        slug = game["slug"]
        state_key = f"xerozify_v2_{slug}"
        try:
            response = session.get(f"{XEROZIFY_URL}/{slug}/current", timeout=15)
            if response.status_code != 200:
                print(f"[xerozify:{slug}] HTTP {response.status_code}")
                continue

            data = response.json()
            content_str, ext, mime_type = extract_xerozify_payload(data)
            version = str(
                data.get("version") or data.get("build") or data.get("id")
                or hashlib.sha256(content_str.encode("utf-8")).hexdigest()[:12]
            )

            if state.get(state_key) == version:
                print(f"[xerozify:{slug}] No changes.")
                continue

            print(f"[xerozify:{slug}] New update detected: {version}")
            embed = {
                "title": f"{game['label']} offsets updated",
                "description": f"**Version / ID:** `{version}`",
                "url": f"{XEROZIFY_URL}/{slug}/current",
                "color": game["color"],
                "footer": {"text": "xerozify.xyz"},
            }
            payload = {"content": "@Offsets", "embeds": [embed]}
            filename = safe_filename(f"{slug}_xerozify_{version}.{ext}")

            announce_update(
                game, payload, {"file": (filename, content_str, mime_type)},
                state_key, version, f"**{game['label']}** (`xerozify.xyz` · `{version}`)",
            )
        except Exception as exc:
            print(f"[xerozify:{slug}] Error: {exc}")

    # 4. Scan summary on every run
    announcements_hook = webhooks.get("announcements", "")
    if announcements_hook and not dry_run:
        if updated_summary:
            games_text = "\n".join(f"• {item}" for item in updated_summary)
            desc = (f"**🕒 Scan time:** `{search_time}`\n\n"
                    f"**📦 Updated games ({len(updated_summary)}):**\n{games_text}")
            embed_color = 0x2ECC71
        else:
            desc = f"**🕒 Scan time:** `{search_time}`\n\n• Scan completed. No new updates."
            embed_color = 0x95A5A6

        summary_embed = {
            "title": "📢 Offset Scan Log",
            "description": desc,
            "color": embed_color,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "footer": {"text": "24/7 Monitor · 17 sources checked"},
        }
        if post_discord(announcements_hook, {"embeds": [summary_embed]}, session=session):
            print("[announcements] Sent.")
    elif dry_run:
        print(f"[dry-run] Summary would report {len(updated_summary)} update(s).")

    if updated_summary and not dry_run:
        save_state(state)
        print(f"[state] Saved {len(updated_summary)} update(s) to state.json")
    elif dry_run:
        print("[dry-run] state.json was not modified.")

    session.close()


def main():
    parser = argparse.ArgumentParser(description="Monitor offset providers and alert Discord.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_FILE,
                        help=f"Local webhook config file (default: {DEFAULT_CONFIG_FILE.name})")
    parser.add_argument("--dry-run", action="store_true",
                        help="Check all sources without posting to Discord or changing state.json")
    parser.add_argument("--loop", type=float, metavar="MINUTES", default=0,
                        help="Repeat the scan every MINUTES (e.g. 15). Default: run once")
    args = parser.parse_args()

    webhooks = load_webhooks(args.config)
    configured = [name for name, url in webhooks.items() if url]
    print(f"[config] Webhooks configured: {', '.join(configured) if configured else 'none'}")
    if not configured and not args.dry_run:
        print(f"[warn] No webhooks found. Add URLs to {args.config.name} (see config.example.json).")

    interval = max(0.0, args.loop)
    while True:
        try:
            run_scan(webhooks, dry_run=args.dry_run)
        except KeyboardInterrupt:
            print("\nStopped.")
            break
        if interval <= 0:
            break
        print(f"[loop] Next scan in {interval:g} minute(s). Press Ctrl+C to stop.")
        try:
            time.sleep(interval * 60)
        except KeyboardInterrupt:
            print("\nStopped.")
            break


if __name__ == "__main__":
    main()
