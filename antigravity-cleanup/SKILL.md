---
name: antigravity-cleanup
description: >-
  Directly clean up local machine user-level Google Antigravity history across
  all local projects in a single step. Deletes local conversations, brain
  artifacts, annotations, context_state, browser_recordings, and CLI brain data
  while protecting the active conversation ($ANTIGRAVITY_CONVERSATION_ID),
  settings, and ~/.gemini/config/. Never touches Gemini web interface history
  (gemini.google.com, aistudio.google.com, or myactivity.google.com).
---

# Antigravity Cleanup Skill (`antigravity-cleanup/`)

Direct, single-step cleanup of local machine user-level Antigravity history across **all local projects**.

## Single-Step Execution

Run this single command immediately (no multi-step audit or confirmation loop required):

```bash
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local --apply
```

What this deletes in one step:
- All synced/local Antigravity conversations across all local projects via `ConversationService/DeleteConversation` (when `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN` are set; skipped automatically if unavailable or unreachable).
- All entries under `~/.gemini/antigravity/` (`brain/`, `conversations/`, `annotations/`, `context_state/`, `browser_recordings/`).
- All entries under `~/.gemini/antigravity-cli/brain/` (never touches `settings.json`).

What is always preserved:
- The active conversation (`$ANTIGRAVITY_CONVERSATION_ID`, including `.pb` / `.db` / `.db-wal` / `.db-shm` / `.pbtxt` / `brain/<id>`).
- `~/.gemini/config/` (global skills, rules, plugins, MCP config) and `~/.gemini/antigravity-cli/settings.json`.
- Consumer Gemini web history (`gemini.google.com`, `aistudio.google.com`, `myactivity.google.com`).

> [!NOTE]
> If the terminal sandbox blocks access to `~/.gemini/antigravity/` or `http://$ANTIGRAVITY_LS_ADDRESS`, re-run that single command outside the sandbox (or ask the user to run it in their terminal).

After running it, report the script's summary (local items removed, bytes freed, API conversations deleted, and protected active ID).

---

## Optional Flags & Other Utilities

- **Dry-run preview**: omit `--apply`.
- **Age filter**: append `--older-than-days <N>`.
- **Single project only**: append `--project <projectId>`.
- **Cache-only / orphan-only / archive**: `--clean-caches`, `--clean-orphans`, `--archive-api`, `--audit`, `--list-api`.
- **Online Antigravity web UI (`antigravity.google.com`)**: see [references/online-cleanup.md](./references/online-cleanup.md) and `antigravity-cleanup/online-cleanup/`.
- **Local storage & `state.vscdb` details**: see [references/local-storage.md](./references/local-storage.md).
