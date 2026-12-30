# Local Antigravity Storage Reference

This reference documents local user-profile paths used by Google Antigravity (App, IDE, and `agy` CLI) and how each directory behaves during cleanup.

## 1. User-Profile Directory Layout

### `~/.gemini/antigravity/`

| Path | Contents | Safe to Clean? | Notes |
| :--- | :--- | :--- | :--- |
| `brain/<conversation-id>/` | Task plans, walkthroughs, artifacts, generated assets | Conditional | Deleting removes standalone artifacts not committed to a repo. Never delete the active `$ANTIGRAVITY_CONVERSATION_ID` directory. |
| `brain/<conversation-id>/scratch/` | Temporary scripts and one-off scratch files | Yes | Safe to purge after a conversation finishes. |
| `brain/<conversation-id>/.system_generated/logs/` | Internal agent execution logs and transcripts (`transcript.jsonl`, `transcript_full.jsonl`) | Conditional | Safe to purge for old/archived conversations. |
| `conversations/` | Session protobuf/database files (`<id>.pb`, `*.db`) | Caution | Deleting permanently removes local chat history for those sessions. Prefer `ConversationService/DeleteConversation` or `UpdateConversation` (`archived: true`). |
| `annotations/` | Per-conversation annotation files (`<id>.pbtxt`) | Caution | Remove alongside `conversations/<id>.pb` when purging a conversation. |
| `context_state/` | Active context buffers and compaction state | Yes (for closed sessions) | Safe to prune for inactive/old sessions. |
| `browser_recordings/` | Screenshots/recordings captured by browser automation | Yes | Often grows large; safe to delete old recordings. |

### Other User-Profile Paths

- `~/.gemini/antigravity-cli/` — CLI settings (`settings.json`) and CLI session/brain state (`brain/`). Do **not** delete `settings.json` during content cleanup.
- `~/.gemini/antigravity-backup/` — Automatic migration backups created by Antigravity updates. Only remove if the user explicitly asks to clear old backups.
- `~/.gemini/config/` — Global user customizations (skills, rules, plugins, `mcp_config.json`). **Do not delete** unless the user explicitly requests resetting global customizations.

---

## 2. `ConversationService` Local API

When executed inside an Antigravity session, the running language server exposes `ConversationService` at `http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/<Method>` with headers:

- `Content-Type: application/json`
- `Connect-Protocol-Version: 1`
- `x-antigravity-csrf-token: $ANTIGRAVITY_CSRF_TOKEN`

Supported methods used by `antigravity-cleanup/scripts/cleanup-local.py`:
- `ListConversations` — Paginates across all projects (`pageSize: 100`, `includeArchived: true`) to list `id`, `metadata.projectId`, `annotations.title`, `annotations.archived`, `state.summary`, and `state.updateTime`.
- `UpdateConversation` — Sets `annotations.archived = true` to hide clutter without losing history.
- `DeleteConversation` — Permanently deletes a conversation and its contents.

---

## 3. Optional: Clearing Reappearing Synced Entries (`state.vscdb`)

If a deleted conversation reappears in the Antigravity IDE / App sidebar due to cached local sync state:

1. Close Antigravity IDE / App first so SQLite is not locked.
2. Locate `state.vscdb`:
   - **macOS**: `~/Library/Application Support/Antigravity/User/globalStorage/state.vscdb` (or `~/.config/Antigravity/User/globalStorage/state.vscdb` if XDG layout is used).
   - **Linux**: `~/.config/Antigravity/User/globalStorage/state.vscdb`
3. Back up `state.vscdb` before editing:
   ```bash
   cp "<path-to-state.vscdb>" "<path-to-state.vscdb>.bak.$(date +%Y%m%d%H%M%S)"
   ```
4. Only if explicitly confirmed by the user, clear the cached trajectory summaries key:
   ```bash
   sqlite3 "<path-to-state.vscdb>" "UPDATE ItemTable SET value = '' WHERE key = 'antigravityUnifiedStateSync.trajectorySummaries';"
   ```
