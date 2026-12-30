# Online Antigravity Cleanup Reference

This reference covers cleaning up Antigravity content across projects **online** (cloud/remote conversations, remote environments, and synced sessions) while strictly protecting Google Gemini consumer web chat history.

## 1. Strict Domain & Scope Rules

### Allowed Targets
- `https://antigravity.google`
- `https://antigravity.google.com`
- Local/synced `ConversationService` (`http://$ANTIGRAVITY_LS_ADDRESS/product.v1.ConversationService/...`)

### Forbidden Targets (NEVER Touch)
- `https://gemini.google.com` (Gemini consumer web interface chat history)
- `https://aistudio.google.com` (Google AI Studio prompts/history)
- `https://myactivity.google.com` (Google My Activity / Gemini Apps Activity)
- Google Account-level data deletion pages

If any workflow, redirect, or link leads to `gemini.google.com`, `aistudio.google.com`, or `myactivity.google.com`, **stop immediately** and do not inspect or modify anything there.

---

## 2. Online Cleanup Workflow

### Phase A: Synced Conversations via `ConversationService`
1. List all conversations across projects:
   ```bash
   python3 antigravity-cleanup/scripts/cleanup-local.py --list-api --include-archived
   ```
2. Group results by `projectId` and `updateTime`, excluding `$ANTIGRAVITY_CONVERSATION_ID`.
3. Ask the user which conversation IDs (or age/project filters) to **archive** (`--archive-api`) or **permanently delete** (`--delete-ids`).

### Phase B: Web-Hosted Remote Conversations & Cloud Environments

Two supported ways to clean up `antigravity.google` / `antigravity.google.com` without touching `gemini.google.com`:

#### Option 1: Online Cleanup Bookmarklet & Guest Chrome Runner (`antigravity-cleanup/online-cleanup/`)
1. Launch Chrome for Testing in Guest mode (no Puppeteer attached during login):
   ```bash
   node ../social-media-utils/chrome-remote-control/launch-chrome.js --service=antigravity
   ```
2. Sign in manually in the Guest browser window and navigate to the project/environment list on `https://antigravity.google.com`.
3. Inject the Antigravity Online Cleanup overlay (strictly host-locked to `antigravity.google` / `antigravity.google.com`):
   ```bash
   node antigravity-cleanup/scripts/cleanup-online.js
   # Or test the minified bookmarklet:
   node antigravity-cleanup/scripts/cleanup-online.js --minified
   ```
4. Use **Scan Page**, **Export JSON** (for audit), **Dry-run mode** (enabled by default), and **Archive Selected** / **Delete Selected** inside the floating overlay. You can also copy the single-line `javascript:(...)` from `antigravity-cleanup/online-cleanup/cleanup.js` into a normal browser bookmark.

#### Option 2: `browser` Subagent Workflow
1. Launch or delegate to the `browser` subagent with these exact instructions:
   - Navigate only to `https://antigravity.google.com` (or `https://antigravity.google`).
   - If a Google sign-in screen appears, pause and ask the user to sign in directly.
   - Never navigate to `gemini.google.com` or `myactivity.google.com`.
   - Open the left sidebar **instance switcher** (above Settings) and **Projects** list to enumerate connected remote environments, cloud sandboxes, and Remote Conversations across projects.
   - Extract and return a structured summary (project/environment name, conversation title, last updated time, status) **without** deleting anything yet.
2. Present the online inventory to the user and ask for explicit confirmation on which Remote Conversations or idle Cloud/Remote Environments to archive, stop, or delete.
3. Resume the same `browser` subagent conversation ID (`send_message`) to execute only the user-approved archive/delete actions in the Antigravity UI (right-click -> Delete Conversation / trash icon / environment cleanup).
4. Verify in the UI that the approved items are removed or archived and report back.

---

## 3. Antigravity CLI (`agy`) Interactive Cleanup

When working directly in `agy`, users can also manage sessions interactively:
- `/resume` (or `/switch`) — Open the conversation picker across local and App threads (`Tab` switches tabs) and delete highlighted items (`Ctrl + Delete`).
- `/clear` (or `/new`) — Reset the active session context.
- `/compact` — Compact older turns into a summary checkpoint.
