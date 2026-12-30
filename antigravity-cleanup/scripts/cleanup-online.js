#!/usr/bin/env node
/**
 * Runner for the Antigravity online cleanup bookmarklet (antigravity-cleanup/online-cleanup/).
 *
 * Connects to an already-open Chrome for Testing Guest tab on
 * antigravity.google / antigravity.google.com and injects the bookmarklet.
 * Explicitly refuses gemini.google.com, aistudio.google.com, and myactivity.google.com.
 */

const path = require('path');
const {
  DEFAULT_PORT,
  connectBrowser,
  loadBookmarkletSource,
  pickTargetPage,
  resolveBookmarkletPath,
} = require('../../../social-media-utils/chrome-remote-control/run-bookmarklet');

const ALLOWED_URL_PATTERNS = ['antigravity.google.com', 'antigravity.google'];
const FORBIDDEN_HOSTS = ['gemini.google.com', 'aistudio.google.com', 'myactivity.google.com'];

function printHelp() {
  console.log(`Usage: node antigravity-cleanup/scripts/cleanup-online.js [options]

Injects the Antigravity Online Cleanup bookmarklet into an open
antigravity.google / antigravity.google.com tab launched via:
  node ../social-media-utils/chrome-remote-control/launch-chrome.js --service=antigravity

Strictly refuses gemini.google.com, aistudio.google.com, and myactivity.google.com.

Options:
  --port=<number>    Remote debugging port (default: ${DEFAULT_PORT})
  --minified         Inject minified antigravity-cleanup/online-cleanup/cleanup.js instead of -source.js
  --source           Inject unminified antigravity-cleanup/online-cleanup/cleanup-source.js (default)
  --wait-ms=<ms>     Wait after injection while streaming console logs (default: 0)
  --help, -h         Show this help message`);
}

/** @param {string[]} argv */
function parseArgs(argv) {
  const opts = {
    port: DEFAULT_PORT,
    preferMinified: false,
    waitMs: 0,
    help: false,
  };

  for (const arg of argv) {
    if (arg === '--help' || arg === '-h') {
      opts.help = true;
    } else if (arg === '--minified') {
      opts.preferMinified = true;
    } else if (arg === '--source') {
      opts.preferMinified = false;
    } else if (arg.startsWith('--port=')) {
      const parsed = Number(arg.slice('--port='.length));
      if (!Number.isFinite(parsed) || parsed <= 0) {
        throw new Error(`Invalid --port value: ${arg}`);
      }
      opts.port = parsed;
    } else if (arg.startsWith('--wait-ms=')) {
      const parsed = Number(arg.slice('--wait-ms='.length));
      if (!Number.isFinite(parsed) || parsed < 0) {
        throw new Error(`Invalid --wait-ms value: ${arg}`);
      }
      opts.waitMs = parsed;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }

  return opts;
}

/** @param {string} rawUrl */
function isAllowedTargetUrl(rawUrl) {
  try {
    const parsed = new URL(rawUrl);
    const host = parsed.hostname.toLowerCase();
    if (FORBIDDEN_HOSTS.some((h) => host === h || host.endsWith(`.${h}`))) {
      return false;
    }
    return ALLOWED_URL_PATTERNS.some((h) => host === h || host.endsWith(`.${h}`));
  } catch {
    return false;
  }
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err instanceof Error ? err.message : String(err));
    process.exit(1);
  }

  if (opts.help) {
    printHelp();
    process.exit(0);
  }

  const baseFile = path.resolve(__dirname, '../online-cleanup/cleanup-source.js');
  const scriptPath = resolveBookmarkletPath(baseFile, opts.preferMinified);
  const scriptSource = loadBookmarkletSource(scriptPath);
  const browser = await connectBrowser(opts.port);

  try {
    const page = await pickTargetPage(browser, ALLOWED_URL_PATTERNS);
    if (!page) {
      throw new Error(
        'No open antigravity.google / antigravity.google.com tab found. ' +
          'Launch Guest Chrome with: node ../social-media-utils/chrome-remote-control/launch-chrome.js --service=antigravity'
      );
    }

    const currentUrl = page.url();
    if (!isAllowedTargetUrl(currentUrl)) {
      throw new Error(
        `Refusing to inject into non-Antigravity URL: ${currentUrl}. ` +
          'Gemini web history and non-Antigravity hosts are strictly excluded.'
      );
    }

    await page.bringToFront();
    console.log(`Target tab: ${currentUrl}`);
    console.log(`Injecting: ${scriptPath}`);
    // Evaluate via CDP Runtime.evaluate so strict unsafe-eval CSP never blocks injection.
    const cdp = await page.createCDPSession();
    try {
      const res = await cdp.send('Runtime.evaluate', {
        expression: scriptSource,
        awaitPromise: false,
      });
      if (res && res.exceptionDetails) {
        const desc =
          (res.exceptionDetails.exception && res.exceptionDetails.exception.description) ||
          res.exceptionDetails.text ||
          'Unknown evaluation error';
        throw new Error(desc);
      }
    } finally {
      await cdp.detach();
    }

    if (opts.waitMs > 0) {
      await new Promise((r) => setTimeout(r, opts.waitMs));
    }
    console.log('Antigravity online cleanup overlay injected.');
  } finally {
    await browser.disconnect();
  }
}

if (require.main === module) {
  main().catch((err) => {
    console.error(err.message);
    process.exit(1);
  });
}

module.exports = { isAllowedTargetUrl, parseArgs };
