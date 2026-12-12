#!/usr/bin/env node
/*
 * Flow の画面構造を調べる。あなたの Mac の Chrome に CDP でつないで、
 * 操作できそうな要素（入力欄・ボタン・ファイル選択）を一覧にして書き出す。
 *
 *   node tools/flow/probe.js                       # 既定 http://127.0.0.1:9222
 *   node tools/flow/probe.js 9333                  # ポート指定
 *
 * 書き出し先: tools/flow/probe_result.json  ＋ tools/flow/probe_result.png
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const PORT = process.argv[2] || '9222';
const OUT = path.join(__dirname, 'probe_result.json');
const SHOT = path.join(__dirname, 'probe_result.png');

(async () => {
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${PORT}`);
  const contexts = browser.contexts();
  if (!contexts.length) throw new Error('コンテキストがない。Chrome が起動しているか確認');

  // Flow のタブを探す。無ければ新しいタブで開く。
  let page = null;
  for (const ctx of contexts) {
    for (const p of ctx.pages()) {
      if (/labs\.google/.test(p.url())) { page = p; break; }
    }
    if (page) break;
  }
  if (!page) {
    page = await contexts[0].newPage();
    await page.goto('https://labs.google/fx/tools/flow', { waitUntil: 'domcontentloaded' });
  }
  await page.bringToFront();
  await page.waitForTimeout(4000);

  const info = await page.evaluate(() => {
    const vis = (el) => {
      const r = el.getBoundingClientRect();
      const s = getComputedStyle(el);
      return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none';
    };
    const desc = (el) => ({
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || null,
      id: el.id || null,
      name: el.getAttribute('name') || null,
      aria: el.getAttribute('aria-label') || null,
      placeholder: el.getAttribute('placeholder') || null,
      role: el.getAttribute('role') || null,
      testid: el.getAttribute('data-testid') || null,
      text: (el.innerText || '').trim().slice(0, 80) || null,
      cls: (el.className && String(el.className).slice(0, 120)) || null,
      box: (() => { const r = el.getBoundingClientRect();
        return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) }; })(),
    });
    const pick = (sel) => Array.from(document.querySelectorAll(sel)).filter(vis).map(desc);
    return {
      url: location.href,
      title: document.title,
      textareas: pick('textarea, [contenteditable="true"]'),
      inputs: pick('input'),
      buttons: pick('button, [role="button"]').slice(0, 120),
      selects: pick('select, [role="combobox"], [role="listbox"]'),
      videos: pick('video').length,
      bodyHead: document.body.innerText.trim().slice(0, 1500),
    };
  });

  fs.writeFileSync(OUT, JSON.stringify(info, null, 2));
  await page.screenshot({ path: SHOT, fullPage: false });
  console.log(`url        : ${info.url}`);
  console.log(`入力欄     : ${info.textareas.length}`);
  console.log(`input      : ${info.inputs.length}`);
  console.log(`ボタン     : ${info.buttons.length}`);
  console.log(`\n書き出し   : ${OUT}\n           : ${SHOT}`);
  await browser.close();
})().catch((e) => { console.error('失敗:', e.message); process.exit(1); });
