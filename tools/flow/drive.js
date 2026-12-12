#!/usr/bin/env node
/*
 * Flow に 9本のプロンプトを順番に投げて、出来た動画を落とす。
 * すでに起動している Chrome に CDP でつないで動かす（ログイン済みのまま使う）。
 *
 *   node tools/flow/drive.js                       # 9本ぜんぶ
 *   node tools/flow/drive.js --only 1,5,9          # 番号を指定
 *   node tools/flow/drive.js --port 9222 --dry     # 投げずに画面だけ確認
 *
 * プロンプト : tools/flow/prompts.json
 * 落とし先   : tools/flow/out/
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = process.argv.slice(2);
const flag = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const has = (n) => args.includes(n);

const PORT = flag('--port', '9222');
const DRY = has('--dry');
const ONLY = (flag('--only', '') || '').split(',').filter(Boolean).map(Number);
const WAIT_MS = Number(flag('--wait', 420000));          // 1本あたりの上限 7分
const OUT = path.join(__dirname, 'out');
const PROMPTS = path.join(__dirname, 'prompts.json');
const URL = flag('--url', 'https://labs.google/fx/tools/flow');   // テスト用に差し替えできる
const MATCH = new RegExp(flag('--match', 'labs\\.google'));

const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

async function findFlowPage(browser) {
  for (const ctx of browser.contexts()) {
    for (const p of ctx.pages()) if (MATCH.test(p.url())) return p;
  }
  const ctx = browser.contexts()[0];
  if (!ctx) throw new Error('Chrome のコンテキストが見つからない');
  const p = await ctx.newPage();
  await p.goto(URL, { waitUntil: 'domcontentloaded' });
  return p;
}

// いちばん大きい、見えている入力欄をプロンプト欄とみなす
async function promptBox(page) {
  const cands = await page.locator('textarea, [contenteditable="true"]').elementHandles();
  let best = null, bestArea = 0;
  for (const el of cands) {
    const b = await el.boundingBox();
    if (!b) continue;
    const area = b.width * b.height;
    if (area > bestArea) { bestArea = area; best = el; }
  }
  if (!best) throw new Error('プロンプト入力欄が見つからない。probe.js の結果を確認');
  return best;
}

async function submit(page, box) {
  // Flow は Enter 送信ではないことが多いので、送信ボタンを探してから Enter を試す
  const labels = [/generate/i, /create/i, /送信/, /生成/, /arrow_forward/i];
  const btns = await page.locator('button:not([disabled]), [role="button"]').elementHandles();
  for (const re of labels) {
    for (const b of btns) {
      const aria = (await b.getAttribute('aria-label')) || '';
      const text = (await b.innerText().catch(() => '')) || '';
      const t = (aria || text).trim();
      if (t && re.test(t)) {
        await b.click({ timeout: 5000 }).catch(() => {});
        return `button:${t}`;
      }
    }
  }
  await box.press('Enter');
  return 'Enter';
}

function videoSources() {
  return Array.from(document.querySelectorAll('video'))
    .map((v) => v.currentSrc || v.src || (v.querySelector('source') || {}).src || '')
    .filter(Boolean);
}

// 新しい <video> が現れて、src が付くまで待つ
async function waitForClip(page, before, limit) {
  const t0 = Date.now();
  while (Date.now() - t0 < limit) {
    const srcs = await page.evaluate(videoSources);
    const fresh = srcs.filter((s) => !before.has(s));
    if (fresh.length) return fresh;
    await page.waitForTimeout(5000);
  }
  return [];
}

async function save(page, url, dest) {
  // ページのクッキーを使って取りに行く（署名付きURLでも通る）
  const b64 = await page.evaluate(async (u) => {
    const r = await fetch(u, { credentials: 'include' });
    const a = new Uint8Array(await r.arrayBuffer());
    let s = '';
    for (let i = 0; i < a.length; i += 0x8000) s += String.fromCharCode.apply(null, a.subarray(i, i + 0x8000));
    return btoa(s);
  }, url);
  fs.writeFileSync(dest, Buffer.from(b64, 'base64'));
  return fs.statSync(dest).size;
}

(async () => {
  if (!fs.existsSync(PROMPTS)) throw new Error(`プロンプトがない: ${PROMPTS}`);
  const all = JSON.parse(fs.readFileSync(PROMPTS, 'utf8'));
  const list = ONLY.length ? all.filter((p) => ONLY.includes(p.no)) : all;
  fs.mkdirSync(OUT, { recursive: true });

  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${PORT}`);
  const page = await findFlowPage(browser);
  await page.bringToFront();
  await page.waitForTimeout(3000);
  log('url:', page.url());

  if (DRY) {
    await page.screenshot({ path: path.join(OUT, '_dry.png') });
    log('画面だけ撮った:', path.join(OUT, '_dry.png'));
    await browser.close();
    return;
  }

  const done = [];
  for (const p of list) {
    log(`--- ${p.no}. ${p.name}`);
    const before = new Set(await page.evaluate(videoSources));

    const box = await promptBox(page);
    await box.click();
    await page.keyboard.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A');
    await page.keyboard.press('Backspace');
    await box.type(p.prompt, { delay: 2 });
    const how = await submit(page, box);
    log('  送信:', how);

    const fresh = await waitForClip(page, before, WAIT_MS);
    if (!fresh.length) { log('  !! 時間内に動画が出なかった。飛ばす'); continue; }

    let i = 0;
    for (const src of fresh) {
      const dest = path.join(OUT, `${String(p.no).padStart(2, '0')}_${p.slug}${i ? '_' + i : ''}.mp4`);
      try {
        const n = await save(page, src, dest);
        log(`  保存: ${path.basename(dest)} (${(n / 1e6).toFixed(1)} MB)`);
        done.push(dest);
      } catch (e) { log('  保存できず:', e.message); }
      i++;
    }
    await page.waitForTimeout(4000);
  }

  log(`完了 ${done.length} 本 → ${OUT}`);
  await browser.close();
})().catch((e) => { console.error('失敗:', e.message); process.exit(1); });
