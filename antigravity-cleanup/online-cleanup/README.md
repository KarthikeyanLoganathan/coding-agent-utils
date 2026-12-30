# Antigravity Online Cleanup Bookmarklet (`antigravity-cleanup/online-cleanup/`)

A browser bookmarklet for `antigravity.google` and `antigravity.google.com` that scans visible Antigravity sessions, conversations, and remote environments, exports a JSON inventory, and supports bulk archiving or deletion in **dry-run mode** by default.

> **Strict Scope Guarantee**: Refuses to run on `gemini.google.com`, `aistudio.google.com`, `myactivity.google.com`, or any non-Antigravity hostname. Gemini web interface history is never touched.

---

## Files

- [`cleanup-source.js`](cleanup-source.js) — Unminified bookmarklet source with host allowlist check, DOM scanner, filterable checklist, JSON inventory export, dry-run toggle, and rate-limited archive/delete controls.
- [`cleanup.js`](cleanup.js) — Minified single-line `javascript:(...)` bookmarklet ready to copy into a browser bookmark URL.

---

## How to Use

### Option 1: Browser Bookmark
1. Open [`cleanup.js`](cleanup.js) and copy its entire single-line `javascript:(...)` contents.
2. Create a bookmark in Chrome / Brave / Edge / Firefox and paste it into the **URL** field.
3. Open `https://antigravity.google.com` and sign in.
4. Click the bookmark to open the **Antigravity Online Cleanup** floating panel:
   - Click **Scan Page** to list visible sessions/environments.
   - Use **Export JSON** to save an audit snapshot.
   - Keep **Dry-run mode** checked to preview actions, then uncheck it when ready to **Archive Selected** or **Delete Selected**.

### Option 2: Guest Chrome + Puppeteer Runner
1. Launch Chrome for Testing in Guest mode without Puppeteer attached during sign-in:
   ```bash
   node ../social-media-utils/chrome-remote-control/launch-chrome.js --service=antigravity
   ```
2. Sign in manually to `https://antigravity.google.com`.
3. Inject the bookmarklet via [`../scripts/cleanup-online.js`](../scripts/cleanup-online.js):
   ```bash
   node antigravity-cleanup/scripts/cleanup-online.js
   # Or test the minified bookmarklet:
   node antigravity-cleanup/scripts/cleanup-online.js --minified
   ```
