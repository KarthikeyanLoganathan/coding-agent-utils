# Coding Agent Utils

Utilities and reusable skills for managing local and online coding agent workflows.

---

## Contents

| Path | Description |
| :--- | :--- |
| [`ag-cleanup.sh`](ag-cleanup.sh) | Shortcut script to purge all local Google Antigravity history across all projects (`--purge-all-local --apply`) |
| [`antigravity-cleanup/`](antigravity-cleanup/README.md) | Reusable Antigravity `SKILL.md` skill, local profile audit/cleanup CLI (`scripts/cleanup-local.py`), unit tests, and online bookmarklet (`online-cleanup/`) |

---

## Quick Start

### Purge all local Antigravity history

```bash
./ag-cleanup.sh
```

This runs:

```bash
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local --apply
```

To preview without deleting anything, omit `--apply`:

```bash
python3 antigravity-cleanup/scripts/cleanup-local.py --purge-all-local
```

### Audit or run targeted local cleanup

```bash
# Audit ~/.gemini/antigravity/ disk usage and orphaned brain folders
python3 antigravity-cleanup/scripts/cleanup-local.py --audit

# List conversations via ConversationService
python3 antigravity-cleanup/scripts/cleanup-local.py --list-api --include-archived

# Preview safe cache cleanup older than 14 days
python3 antigravity-cleanup/scripts/cleanup-local.py --clean-caches --older-than-days 14
```

### Install `antigravity-cleanup` as a skill

Global (all projects):

```bash
mkdir -p ~/.gemini/config/skills
ln -s "$(pwd)/antigravity-cleanup" ~/.gemini/config/skills/antigravity-cleanup
```

Workspace-scoped (single repository):

```bash
mkdir -p .agents/skills
ln -s "../../antigravity-cleanup" .agents/skills/antigravity-cleanup
```

### Run tests

```bash
python3 -m unittest -v antigravity-cleanup/scripts/test_cleanup_local.py
```

---

## Safety Guarantees

- **Dry-run by default** in `cleanup-local.py` (no changes unless `--apply` is passed). Note that `./ag-cleanup.sh` passes `--apply` directly.
- **Active session protection**: preserves `$ANTIGRAVITY_CONVERSATION_ID`, `~/.gemini/config/`, and `~/.gemini/antigravity-cli/settings.json`.
- **Gemini web isolation**: never touches `gemini.google.com`, `aistudio.google.com`, or `myactivity.google.com`.

---

## Requirements

- **Python 3** (standard library only) for `cleanup-local.py` and its unit tests
- **Node.js** *(optional)* for injecting the online cleanup bookmarklet (`antigravity-cleanup/scripts/cleanup-online.js`)

See [`antigravity-cleanup/README.md`](antigravity-cleanup/README.md) for full CLI flags, online bookmarklet instructions, and reference documentation.
