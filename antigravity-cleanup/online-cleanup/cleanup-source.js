(function () {
  const PANEL_ID = '__agy_online_cleanup_panel';
  const STATE_KEY = '__agyOnlineCleanupState';
  const ALLOWED_HOSTS = ['antigravity.google', 'antigravity.google.com'];
  const FORBIDDEN_HOSTS = ['gemini.google.com', 'aistudio.google.com', 'myactivity.google.com'];

  try {
    const host = (window.location.hostname || '').toLowerCase();
    const isForbidden = FORBIDDEN_HOSTS.some((h) => host === h || host.endsWith('.' + h));
    const isAllowed = ALLOWED_HOSTS.some((h) => host === h || host.endsWith('.' + h));

    if (isForbidden || !isAllowed) {
      window.alert(
        'Antigravity Online Cleanup aborted.\n\n' +
          'Current host: ' +
          (host || '(unknown)') +
          '\nThis tool only runs on antigravity.google or antigravity.google.com and ' +
          'never touches gemini.google.com, aistudio.google.com, or myactivity.google.com.'
      );
      return;
    }

    const existing = document.getElementById(PANEL_ID);
    if (existing) {
      existing.style.display = existing.style.display === 'none' ? 'flex' : 'none';
      return;
    }

    const state = (/** @type {any} */ (window)[STATE_KEY] = {
      items: /** @type {Array<{key: string, id: string, href: string, title: string, element: Element}>} */ ([]),
      selected: /** @type {Set<string>} */ (new Set()),
      running: false,
      stopRequested: false,
    });

    /** @param {number} ms */
    const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

    /** @param {Element|null|undefined} el */
    function isVisible(el) {
      if (!el || !el.getBoundingClientRect) return false;
      const rect = el.getBoundingClientRect();
      const style = window.getComputedStyle(el);
      return (
        rect.width > 0 &&
        rect.height > 0 &&
        style.display !== 'none' &&
        style.visibility !== 'hidden'
      );
    }

    /** @param {string|null|undefined} raw */
    function cleanText(raw) {
      return (raw || '').replace(/\s+/g, ' ').trim();
    }

    /**
     * @param {string} selector
     * @param {Document|ShadowRoot|Element} [root]
     * @returns {Element[]}
     */
    function queryAllDeep(selector, root) {
      /** @type {Element[]} */
      const results = [];
      const visited = new Set();
      /** @param {Document|ShadowRoot|Element|null|undefined} node */
      const walk = (node) => {
        if (!node || visited.has(node)) return;
        visited.add(node);
        if (node.querySelectorAll) {
          const matches = node.querySelectorAll(selector);
          for (const m of matches) results.push(m);
          const all = node.querySelectorAll('*');
          for (const el of all) {
            if (el.shadowRoot) walk(el.shadowRoot);
          }
        }
      };
      walk(root || document);
      return results;
    }

    /**
     * @param {Document|ShadowRoot|Element|null} container
     * @param {string[]} keywords
     * @returns {HTMLElement|null}
     */
    function matchActionButton(container, keywords) {
      if (!container) return null;
      const buttons = queryAllDeep('button, [role="button"], [role="menuitem"]', container);
      for (const btn of buttons) {
        if (!isVisible(btn)) continue;
        const label = cleanText(
          [
            btn.getAttribute('aria-label'),
            btn.getAttribute('title'),
            btn.getAttribute('data-tooltip'),
            btn.textContent,
          ]
            .filter(Boolean)
            .join(' ')
        ).toLowerCase();
        if (keywords.some((kw) => label.includes(kw))) {
          return /** @type {HTMLElement} */ (btn);
        }
      }
      return null;
    }

    function scanVisibleItems() {
      const candidates = queryAllDeep(
        'nav a[href], aside a[href], [role="listitem"], [role="treeitem"], [role="row"], [data-conversation-id], [data-session-id]',
        document
      );
      const seen = new Set();
      const items = [];

      for (const el of candidates) {
        if (el.closest && el.closest('#' + PANEL_ID)) continue;
        if (!isVisible(el)) continue;

        const convId =
          el.getAttribute('data-conversation-id') ||
          el.getAttribute('data-session-id') ||
          '';
        const href = el.getAttribute('href') || '';
        const rawTitle = cleanText(el.getAttribute('aria-label') || el.textContent);
        if (!rawTitle || rawTitle.length < 2) continue;

        const lower = rawTitle.toLowerCase();
        if (
          !convId &&
          !href.includes('conversation') &&
          !href.includes('session') &&
          !href.includes('project') &&
          !href.includes('thread') &&
          !(el.closest && el.closest('nav, aside, [role="list"], [role="tree"]'))
        ) {
          continue;
        }
        if (['settings', 'new conversation', 'sign out', 'help'].includes(lower)) continue;

        const key = convId || href || rawTitle;
        if (seen.has(key)) continue;
        seen.add(key);

        items.push({
          key,
          id: convId,
          href,
          title: rawTitle.slice(0, 140),
          element: el,
        });
      }

      state.items = items;
      const validKeys = new Set(items.map((it) => it.key));
      for (const k of Array.from(state.selected)) {
        if (!validKeys.has(k)) state.selected.delete(k);
      }
      return items;
    }

    /** @param {Element} node */
    function clearChildren(node) {
      if (node.replaceChildren) {
        node.replaceChildren();
        return;
      }
      while (node.firstChild) {
        node.removeChild(node.firstChild);
      }
    }

    function buildPanel() {
      const mountTarget = document.body || document.documentElement;
      if (!mountTarget) {
        window.alert('Antigravity Online Cleanup: page DOM is not ready yet.');
        return;
      }

      const panel = document.createElement('div');
      panel.id = PANEL_ID;
      panel.style.cssText =
        'position:fixed;top:16px;right:16px;width:400px;max-height:82vh;z-index:2147483647;' +
        'background:#111827;color:#f9fafb;border:1px solid #374151;border-radius:12px;' +
        'box-shadow:0 16px 40px rgba(0,0,0,0.45);font-family:system-ui,-apple-system,sans-serif;' +
        'font-size:13px;display:flex;flex-direction:column;overflow:hidden;';

      const header = document.createElement('div');
      header.style.cssText =
        'display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 14px;' +
        'background:#1f2937;border-bottom:1px solid #374151;font-weight:600;';

      const titleSpan = document.createElement('span');
      titleSpan.textContent = 'Antigravity Online Cleanup';
      const hostSpan = document.createElement('span');
      hostSpan.textContent = host;
      hostSpan.style.cssText = 'font-size:11px;color:#9ca3af;font-weight:400;margin-left:auto;';

      const closeBtn = document.createElement('button');
      closeBtn.textContent = '×';
      closeBtn.title = 'Hide panel';
      closeBtn.style.cssText =
        'background:none;border:none;color:#9ca3af;font-size:18px;cursor:pointer;padding:0 4px;';
      closeBtn.onclick = () => {
        panel.style.display = 'none';
      };
      header.append(titleSpan, hostSpan, closeBtn);

      const body = document.createElement('div');
      body.style.cssText =
        'padding:12px 14px;display:flex;flex-direction:column;gap:8px;overflow:hidden;flex:1;';

      const notice = document.createElement('div');
      notice.style.cssText =
        'font-size:11px;color:#93c5fd;background:#1e3a8a33;border:1px solid #1d4ed855;' +
        'border-radius:6px;padding:6px 8px;';
      notice.textContent =
        'Scope locked to ' + host + '. Gemini web history (gemini.google.com) is never touched.';

      const controlsRow = document.createElement('div');
      controlsRow.style.cssText = 'display:flex;gap:6px;flex-wrap:wrap;';

      /**
       * @param {string} label
       * @param {string} [bg]
       */
      const mkBtn = (label, bg) => {
        const b = document.createElement('button');
        b.textContent = label;
        b.style.cssText =
          'border:1px solid #4b5563;border-radius:6px;padding:5px 9px;font-size:12px;' +
          'cursor:pointer;color:#f9fafb;background:' +
          (bg || '#374151') +
          ';';
        return b;
      };

      const scanBtn = mkBtn('Scan Page', '#2563eb');
      const selectAllBtn = mkBtn('Select Visible');
      const clearSelBtn = mkBtn('Clear');
      const exportBtn = mkBtn('Export JSON');
      controlsRow.append(scanBtn, selectAllBtn, clearSelBtn, exportBtn);

      const filterInput = document.createElement('input');
      filterInput.type = 'text';
      filterInput.placeholder = 'Filter by title, project, or ID...';
      filterInput.style.cssText =
        'width:100%;box-sizing:border-box;padding:6px 8px;border-radius:6px;' +
        'border:1px solid #4b5563;background:#0f172a;color:#f9fafb;font-size:12px;';

      const listEl = document.createElement('div');
      listEl.style.cssText =
        'flex:1;min-height:140px;max-height:240px;overflow-y:auto;border:1px solid #374151;' +
        'border-radius:6px;background:#0f172a;padding:6px;display:flex;flex-direction:column;gap:4px;';

      const dryRunLabel = document.createElement('label');
      dryRunLabel.style.cssText =
        'display:flex;align-items:center;gap:6px;font-size:12px;color:#fcd34d;cursor:pointer;';
      const dryRunCheck = document.createElement('input');
      dryRunCheck.type = 'checkbox';
      dryRunCheck.checked = true;
      dryRunLabel.append(dryRunCheck, document.createTextNode('Dry-run mode (preview only, no clicks)'));

      const actionRow = document.createElement('div');
      actionRow.style.cssText = 'display:flex;gap:6px;';
      const archiveBtn = mkBtn('Archive Selected', '#d97706');
      const deleteBtn = mkBtn('Delete Selected', '#dc2626');
      const stopBtn = mkBtn('Stop', '#4b5563');
      stopBtn.disabled = true;
      actionRow.append(archiveBtn, deleteBtn, stopBtn);

      const logEl = document.createElement('div');
      logEl.style.cssText =
        'font-family:ui-monospace,monospace;font-size:11px;color:#d1d5db;background:#030712;' +
        'border:1px solid #374151;border-radius:6px;padding:6px 8px;max-height:90px;overflow-y:auto;white-space:pre-wrap;';

      /** @param {string} msg */
      const appendLog = (msg) => {
        const line = '[' + new Date().toLocaleTimeString() + '] ' + msg;
        logEl.textContent = logEl.textContent ? logEl.textContent + '\n' + line : line;
        logEl.scrollTop = logEl.scrollHeight;
      };

      const getFilteredItems = () => {
        const q = cleanText(filterInput.value).toLowerCase();
        if (!q) return state.items;
        return state.items.filter(
          (it) =>
            it.title.toLowerCase().includes(q) ||
            it.id.toLowerCase().includes(q) ||
            it.href.toLowerCase().includes(q)
        );
      };

      const renderList = () => {
        clearChildren(listEl);
        const filtered = getFilteredItems();
        if (filtered.length === 0) {
          const empty = document.createElement('div');
          empty.style.cssText = 'color:#9ca3af;padding:8px;text-align:center;font-size:12px;';
          empty.textContent = state.items.length
            ? 'No scanned items match the filter.'
            : 'Click "Scan Page" to list visible Antigravity sessions/environments.';
          listEl.appendChild(empty);
          return;
        }

        for (const item of filtered) {
          const row = document.createElement('label');
          row.style.cssText =
            'display:flex;align-items:flex-start;gap:6px;padding:4px 6px;border-radius:4px;' +
            'cursor:pointer;background:#1e293b66;';
          const cb = document.createElement('input');
          cb.type = 'checkbox';
          cb.checked = state.selected.has(item.key);
          cb.onchange = () => {
            if (cb.checked) state.selected.add(item.key);
            else state.selected.delete(item.key);
          };
          const text = document.createElement('span');
          text.style.cssText = 'word-break:break-word;line-height:1.3;';
          text.textContent = item.title;
          row.append(cb, text);
          listEl.appendChild(row);
        }
      };

      scanBtn.onclick = () => {
        const found = scanVisibleItems();
        renderList();
        appendLog('Scanned ' + found.length + ' visible Antigravity item(s).');
      };

      selectAllBtn.onclick = () => {
        for (const it of getFilteredItems()) state.selected.add(it.key);
        renderList();
        appendLog('Selected ' + state.selected.size + ' item(s).');
      };

      clearSelBtn.onclick = () => {
        state.selected.clear();
        renderList();
        appendLog('Cleared selection.');
      };

      exportBtn.onclick = () => {
        const payload = {
          host,
          url: window.location.href,
          scannedAt: new Date().toISOString(),
          items: state.items.map(({ key, id, href, title }) => ({ key, id, href, title })),
        };
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'antigravity-online-inventory-' + Date.now() + '.json';
        a.click();
        URL.revokeObjectURL(a.href);
        appendLog('Exported ' + payload.items.length + ' item(s) to JSON.');
      };

      filterInput.oninput = renderList;

      /** @param {'archive'|'delete'} actionKind */
      async function runBulkAction(actionKind) {
        if (state.running) return;
        const targets = state.items.filter((it) => state.selected.has(it.key));
        if (targets.length === 0) {
          appendLog('No items selected.');
          return;
        }

        const dryRun = dryRunCheck.checked;
        if (!dryRun) {
          const verb = actionKind === 'delete' ? 'PERMANENTLY DELETE' : 'ARCHIVE';
          const ok = window.confirm(
            verb + ' ' + targets.length + ' selected Antigravity item(s) on ' + host + '?'
          );
          if (!ok) {
            appendLog('Cancelled by user.');
            return;
          }
        }

        state.running = true;
        state.stopRequested = false;
        stopBtn.disabled = false;

        const keywords = actionKind === 'delete' ? ['delete', 'remove', 'trash'] : ['archive'];
        let processed = 0;

        for (const item of targets) {
          if (state.stopRequested) {
            appendLog('Stopped by user after ' + processed + ' item(s).');
            break;
          }
          if (dryRun) {
            appendLog('[DRY-RUN] Would ' + actionKind + ': ' + item.title);
            processed += 1;
            continue;
          }

          item.element.scrollIntoView({ block: 'center' });
          await sleep(150);

          let btn = matchActionButton(item.element, keywords);
          if (!btn) {
            const menuBtn = matchActionButton(item.element, ['more', 'options', 'menu', '...']);
            if (menuBtn) {
              menuBtn.click();
              await sleep(250);
              btn = matchActionButton(document.body, keywords);
            }
          }

          if (!btn) {
            appendLog('[SKIP] No ' + actionKind + ' button found for: ' + item.title);
            continue;
          }

          btn.click();
          await sleep(300);

          const dialog = queryAllDeep('[role="dialog"], [role="alertdialog"]', document)[0] || null;
          const confirmBtn = matchActionButton(dialog, keywords.concat(['confirm', 'yes']));
          if (confirmBtn) {
            confirmBtn.click();
            await sleep(400);
          }

          state.selected.delete(item.key);
          processed += 1;
          appendLog('[' + actionKind.toUpperCase() + '] ' + item.title);
          await sleep(350);
        }

        state.running = false;
        stopBtn.disabled = true;
        if (!dryRun) {
          scanVisibleItems();
          renderList();
        }
        appendLog('Finished ' + actionKind + ' (' + processed + '/' + targets.length + ').');
      }

      archiveBtn.onclick = () => runBulkAction('archive');
      deleteBtn.onclick = () => runBulkAction('delete');
      stopBtn.onclick = () => {
        state.stopRequested = true;
      };

      body.append(notice, controlsRow, filterInput, listEl, dryRunLabel, actionRow, logEl);
      panel.append(header, body);
      mountTarget.appendChild(panel);

      scanVisibleItems();
      renderList();
      appendLog('Ready. Scanned ' + state.items.length + ' visible item(s).');
    }

    buildPanel();
  } catch (err) {
    console.error('[Antigravity Online Cleanup]', err);
    window.alert('Antigravity Online Cleanup error: ' + (err instanceof Error ? err.message : String(err)));
  }
})();
