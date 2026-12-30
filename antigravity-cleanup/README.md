# Antigravity Cleanup (`antigravity-cleanup/`)

A reusable Antigravity `SKILL.md` subproject and Python audit/cleanup helper for cleaning up Google Antigravity content across projects **locally at the user profile level** and **online across Antigravity web/cloud surfaces**, while **never touching Gemini web interface history** (`gemini.google.com`).

---

## Files

| File | Purpose |
| :--- | :--- |
| [`SKILL.md`](SKILL.md) | Main Antigravity skill prompt & execution runbook (`antigravity-cleanup`) |
| [`scripts/`](scripts/README.md) | Local profile cleanup CLI (`cleanup-local.py`), tests, and online bookmarklet runner (`cleanup-online.js`) |
| [`online-cleanup/`](online-cleanup/README.md) | Browser bookmarklet (`cleanup-source.js` / `cleanup.js`) for `antigravity.google` / `antigravity.google.com` |
| [`references/`](references/README.md) | Progressive-disclosure docs for local storage (`local-storage.md`) and online cleanup (`online-cleanup.md`) |

---

## Installing as an Antigravity Skill

### Global (Available Across All Projects)
Copy or symlink `antigravity-cleanup/` into `~/.gemini/config/skills/antigravity-cleanup`:

```bash
mkdir -p ~/.gemini/config/skills
ln -s "$(pwd)/antigravity-cleanup" ~/.gemini/config/skills/antigravity-cleanup
```

### Workspace-Scoped (Single Repository)
Copy or symlink `antigravity-cleanup/` into `.agents/skills/antigravity-cleanup`:

```bash
mkdir -p .agents/skills
ln -s "../../antigravity-cleanup" .agents/skills/antigravity-cleanup
```

Once installed, invoke the skill in Antigravity by asking the agent to clean up Antigravity conversations/artifacts (or referencing `antigravity-cleanup` / `antigravity-cleanup/SKILL.md`).

---

## Quick CLI Usage (`scripts/cleanup-local.py`)

### Direct Single-Step Local Cleanup (All Local Projects)

```bash
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local --apply
```

Deletes local Antigravity history across all local projects (`~/.gemini/antigravity/` subdirs, `~/.gemini/antigravity-cli/brain/`, and `ConversationService/DeleteConversation` when available) while protecting `$ANTIGRAVITY_CONVERSATION_ID`, `settings.json`, `~/.gemini/config/`, and Gemini web history. Omit `--apply` for a dry-run preview.

### Optional Granular Commands

All commands default to **dry-run** unless `--apply` is explicitly passed:

```bash
# 1. Audit local ~/.gemini/antigravity/ disk usage and orphaned brain folders
python3 antigravity-cleanup/scripts/cleanup-local.py --audit

# 2. List conversations from ConversationService across all projects
python3 antigravity-cleanup/scripts/cleanup-local.py --list-api --include-archived

# 3. Preview safe cache cleanup (scratch, logs, browser_recordings, context_state) older than 14 days
python3 antigravity-cleanup/scripts/cleanup-local.py --clean-caches --older-than-days 14

# 4. Apply safe cache cleanup (preserves conversations/ and annotations/)
python3 antigravity-cleanup/scripts/cleanup-local.py --clean-caches --older-than-days 14 --apply

# 5. Preview archiving conversations older than 30 days via ConversationService
python3 antigravity-cleanup/scripts/cleanup-local.py --archive-api --older-than-days 30
```

---

## Online Bookmarklet Usage (`online-cleanup/`)

1. Launch Guest Chrome without Puppeteer attached during Google sign-in:
   ```bash
   node ../social-media-utils/chrome-remote-control/launch-chrome.js --service=antigravity
   ```
2. Sign in manually to `https://antigravity.google.com`.
3. Inject the overlay:
   ```bash
   node antigravity-cleanup/scripts/cleanup-online.js
   ```
   Or copy the single-line `javascript:(...)` from [`online-cleanup/cleanup.js`](online-cleanup/cleanup.js) into a browser bookmark.

---

## Safety Guarantees

- **Dry-run by default**: No files or conversations are modified unless `--apply` is specified.
- **Active session protection**: Automatically excludes `$ANTIGRAVITY_CONVERSATION_ID` from all cleanup actions.
- **Gemini web isolation**: Explicitly forbids navigating to or modifying `gemini.google.com`, `aistudio.google.com`, or `myactivity.google.com`.
