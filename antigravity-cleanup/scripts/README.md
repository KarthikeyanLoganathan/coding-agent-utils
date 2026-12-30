# Antigravity Cleanup Scripts (`antigravity-cleanup/scripts/`)

CLI utilities and unit tests supporting the `antigravity-cleanup` skill ([`../SKILL.md`](../SKILL.md)).

---

## Files

- [`cleanup-local.py`](cleanup-local.py) — Python 3 (stdlib-only) CLI to audit `~/.gemini/antigravity/`, remove disposable caches (`scratch/`, `.system_generated/logs/`, `browser_recordings/`, `context_state/`), clean orphaned `brain/<id>` directories, and list/archive/delete synced conversations via `ConversationService`. Runs in dry-run mode unless `--apply` is passed and always protects `$ANTIGRAVITY_CONVERSATION_ID`.
- [`test_cleanup_local.py`](test_cleanup_local.py) — `unittest` suite testing dry-run safety, active-session protection, orphan detection, and mocked `ConversationService` calls against isolated temp directories.
- [`cleanup-online.js`](cleanup-online.js) — Node/Puppeteer injector that attaches to an open Guest Chrome tab on `antigravity.google` / `antigravity.google.com` (refusing `gemini.google.com`, `aistudio.google.com`, and `myactivity.google.com`) and runs [`../online-cleanup/cleanup-source.js`](../online-cleanup/cleanup-source.js) (or `--minified`).

---

## Usage

```bash
# Direct single-step purge of all local Antigravity history across all projects
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local --apply

# Preview the purge without deleting
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local

# Audit local profile storage (read-only)
python3 antigravity-cleanup/scripts/cleanup-local.py --audit

# List conversations via ConversationService
python3 antigravity-cleanup/scripts/cleanup-local.py --list-api --include-archived

# Preview & apply safe cache cleanup (older than 14 days)
python3 antigravity-cleanup/scripts/cleanup-local.py --clean-caches --older-than-days 14
python3 antigravity-cleanup/scripts/cleanup-local.py --clean-caches --older-than-days 14 --apply

# Run local cleanup unit tests
python3 -m unittest -v antigravity-cleanup/scripts/test_cleanup_local.py

# Inject online cleanup bookmarklet into Guest Chrome tab on antigravity.google.com
node antigravity-cleanup/scripts/cleanup-online.js
```
