# 🎯 Offset Watcher 24/7

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-24%2F7-2088FF?style=for-the-badge&logo=github-actions&logoColor=white)
![Discord](https://img.shields.io/badge/Discord-Webhooks-5865F2?style=for-the-badge&logo=discord&logoColor=white)
![Sources](https://img.shields.io/badge/Monitored_Sources-17-2ECC71?style=for-the-badge)

An automated, serverless offset tracker that monitors **17 endpoints across 3 offset providers** for 9 competitive games. Whenever a game updates and new offsets or dumps are published, the bot automatically extracts the `.hpp` or `.json` file and posts it directly to your **Discord** channels.

---

## ⚙️ How It Works

1. **Scheduled Trigger:** The workflow runs every 5 minutes via GitHub's built-in `schedule` trigger — the fastest interval GitHub supports (no external service or token required). An optional `cron-job.org` setup is documented below if you need stricter timing.
2. **Multi-Source Scraping:** `check_offsets.py` queries the APIs of **CheatOffsets**, **KittyHook**, and **Xerozify** across 17 game endpoints.
3. **Version & Build Comparison:** Each fetched build ID, version string, or file hash is compared against the last known version saved in `state.json`.
4. **Instant Discord Delivery:**
   - **Game Channels:** If a new version is detected, the bot posts a rich embed pinging `@Offsets` with the ready-to-use `.hpp` (C++ header) or `.json` dump attached.
   - **Status / Log Channel:** Only when games actually update, a summary embed listing the changes is sent to your announcements channel. Scans with no changes are silent — no constant spam.
5. **Automatic State Persistence:** If any updates were found, GitHub Actions automatically commits and pushes the updated `state.json` back to the repository so you never get duplicate alerts.

---

## 💻 Run It Locally on Windows

You do **not** need GitHub to use this bot — this PC can do the scanning and posting itself.

1. **Install Python 3** from [python.org](https://www.python.org/downloads/) (check “Add python.exe to PATH” during setup).
2. **Create Discord webhooks** (see Step 2 below) and paste each URL into `config.json` next to its game name, **or** create a `.env` file with lines like `WEBHOOK_RUST=https://discord.com/api/webhooks/...`. Leave unused ones empty. `announcements` is the status/log channel and receives a summary only when games actually update. To enter URLs privately, ask the assistant to open the masked local setup page — it writes the `.env` file without showing the URLs in chat.
3. **Test safely:** open a terminal in this folder and run `py check_offsets.py --dry-run`. It checks all 17 sources and prints what *would* be posted, without sending anything or modifying `state.json`.
4. **Start alerts:**
   - Double-click `run_once.bat` for a single scan, or
   - Double-click `run_24_7.bat` to repeat the scan every 5 minutes (keep the window open; press `Ctrl+C` to stop).
   - Or run `py check_offsets.py --loop 5` manually.
5. **Custom config:** use a different file with `py check_offsets.py --config my_webhooks.json`.

Webhook URLs are read from `config.json` on this machine. Environment variables (used by GitHub Actions) take priority when present, so the same script works in both places. `config.json` is listed in `.gitignore` — never commit real webhook URLs.

> Tip: `state.json` remembers the last announced build. The first scan after you add a webhook posts the current builds for that game; later scans only post genuine updates. If a Discord post fails, that game's state is **not** advanced, so the alert is retried on the next scan.

> Moving to GitHub Actions hosting? Stop the local `run_24_7.bat` first — two machines writing `state.json` can cause duplicate alerts or conflicts. Run `set_secrets.ps1` to upload the URLs from your local `.env` to GitHub Secrets without printing them (requires GitHub CLI and `gh auth login`).

---

## 🌐 Websites & Data Sources Used

This tracker pulls live offset data from the following three public websites:

1. **[CheatOffsets (`cheatoffsets.com`)](https://www.cheatoffsets.com)**
   - **Endpoint:** `https://www.cheatoffsets.com/api/games/{game}/current`
   - **Output:** Extracts `.json` offset maps or parses C++ `.hpp` code blocks from markdown.
   - **Tracked Games (5):** Fortnite, Rust, FiveM, CS2, Roblox.

2. **[KittyHook (`offsets.kittyhook.vip`)](https://offsets.kittyhook.vip)**
   - **Endpoints:** `https://offsets.kittyhook.vip/api/{game}/latest` & `https://offsets.kittyhook.vip/games/{game}/{file}`
   - **Output:** Downloads `offsets.hpp` / `Offsets.hpp` / `client_dll.hpp` directly (falls back to `offsets.json` if unavailable).
   - **Tracked Games (8):** Fortnite, Rust, FiveM, CS2, Roblox, Rob Run, Retrac, Valorant.

3. **[Xerozify (`xerozify.xyz`)](https://xerozify.xyz)**
   - **Endpoint:** `https://xerozify.xyz/api/offsets/games/{game}/current`
   - **Output:** Extracts structured `.json` dumps or C++ `.hpp` headers.
   - **Tracked Games (4):** Rust, Rainbow Six Siege, FiveM, Valorant.

### Coverage Matrix & Required Secrets

| Game | CheatOffsets | KittyHook | Xerozify | GitHub Secret Name |
| :--- | :---: | :---: | :---: | :--- |
| **Fortnite** | ✅ | ✅ | — | `WEBHOOK_FORTNITE` |
| **Rust** | ✅ | ✅ | ✅ | `WEBHOOK_RUST` |
| **FiveM** | ✅ | ✅ | ✅ | `WEBHOOK_FIVEM` |
| **CS2** | ✅ | ✅ | — | `WEBHOOK_CS2` |
| **Roblox** | ✅ | ✅ | — | `WEBHOOK_ROBLOX` |
| **Valorant** | — | ✅ | ✅ | `WEBHOOK_VALORANT` |
| **Rainbow Six Siege** | — | — | ✅ | `WEBHOOK_R6` |
| **Rob Run** | — | ✅ | — | `WEBHOOK_ROBRUN` |
| **Retrac** | — | ✅ | — | `WEBHOOK_RETRAC` |
| **Scan Log / Status** | *All* | *All* | *All* | `WEBHOOK_ANUNCIOS` |

---

## 📖 Setup & Installation Manual

Follow these steps to deploy your own 24/7 instance completely free—no VPS or local PC required.

### Step 1: Fork the Repository
1. Click the **Fork** button at the top-right corner of this repository to copy it to your GitHub account.
2. Keep your forked repository **Public**. GitHub provides **unlimited free Actions minutes** for public repositories, allowing the bot to run every 5 minutes all year at zero cost.

### Step 2: Create Discord Webhooks
1. Open your Discord server and go to **Edit Channel** (gear icon) → **Integrations** → **Webhooks** → **New Webhook** for each game channel you want to receive alerts in.
2. Create one additional webhook in a dedicated status/log channel (e.g., `#announcements` or `#scan-logs`).
3. Copy each webhook URL.

### Step 3: Add Webhooks to GitHub Secrets
Never paste webhook URLs directly into the code. Store them securely as encrypted secrets:
1. In your forked GitHub repository, go to **Settings** → **Secrets and variables** → **Actions**.
2. Click **New repository secret**.
3. Create secrets using the exact names from the table above (`WEBHOOK_ANUNCIOS`, `WEBHOOK_FORTNITE`, `WEBHOOK_RUST`, etc.) and paste the corresponding Discord webhook URL as the value.
   > **Tip:** If you don't want alerts for a specific game, simply skip creating its secret. The script will safely skip any game without a configured webhook.

### Step 4: Enable Workflow Write Permissions
The bot needs permission to update `state.json` inside your repository whenever a new build is detected:
1. Go to **Settings** → **Actions** → **General**.
2. Scroll down to **Workflow permissions**.
3. Select **Read and write permissions** and click **Save**.

### Step 5: Automation (already configured)
`watcher.yaml` contains `schedule: - cron: '*/5 * * * *'`, so GitHub runs the scan every 5 minutes automatically — the shortest interval GitHub allows. **No token and no external cron service are needed.** You can still trigger it manually with **Run workflow**.

> Note: GitHub can delay scheduled runs during peak hours. A second workflow, `keepalive.yaml`, makes a tiny weekly commit so GitHub never disables the schedules after 60 days of inactivity. If you need stricter timing, you can additionally use `cron-job.org`:
> 1. Create a classic personal access token with only the **`workflow`** scope (profile → Settings → Developer settings → Personal access tokens → Tokens (classic)).
> 2. At [cron-job.org](https://cron-job.org), create a job every 1 minute for near-real-time alerts:
>    - **URL:** `https://api.github.com/repos/YOUR_USERNAME/offset-watcher/actions/workflows/watcher.yaml/dispatches`
>    - **Method:** `POST`, headers `Authorization: Bearer YOUR_TOKEN`, `Accept: application/vnd.github+json`, `User-Agent: offset-watcher`
>    - **Body:** `{"ref":"main"}`
>
> Keep the token private — never paste it into code or chat.

### Step 6: Run Your First Test
1. Go to the **Actions** tab in your GitHub repository.
2. Select **Check Offsets** on the left sidebar, click **Run workflow** → **Run workflow**.
3. Within ~20 seconds, any newly detected builds will be posted to their respective game channels, plus an **Offset Scan Log** embed in the status channel. If nothing changed, Discord stays silent — check the run log in Actions to confirm the scan ran.

---

## 📁 Repository Structure

```text
offset-watcher/
├── .github/
│   └── workflows/
│       └── watcher.yaml     # GitHub Actions workflow definition & auto-commit step
├── check_offsets.py         # Scraper, parser, and Discord webhook notifier
├── config.example.json      # Template showing every webhook key
├── config.json              # Your local webhook URLs (gitignored, not committed)
├── .env                     # Alternative local webhook URLs (gitignored, not committed)
├── requirements.txt         # Python dependency (requests)
├── run_once.bat             # Windows: install deps + run one scan
├── run_24_7.bat             # Windows: install deps + scan every 5 minutes
├── publish.ps1              # Create the GitHub repo, push, and upload secrets
├── set_secrets.ps1          # Upload .env webhooks to GitHub Secrets via gh CLI
├── state.json               # Stores the latest notified build/version ID per source
└── README.md                # Documentation & setup guide
