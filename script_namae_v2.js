const { Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ShadingType } = require('docx');
const fs = require('fs');
const path = require('path');

const OUT_DIR = process.argv[2] || '/mnt/user-data/outputs';
const OUT_DOCX = path.join(OUT_DIR, '台本_なまえの、理由_v2.docx');
const OUT_TXT  = path.join(OUT_DIR, 'Vrew用_なまえの、理由_v2_ナレーション.txt');
const VOICE = path.join(__dirname, 'video/73_namae/voice.txt');

const F = 'Noto Sans JP';
const h1 = (t) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_1, spacing: { before: 400, after: 200 } });
const h2 = (t) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_2, spacing: { before: 300, after: 160 } });
const body = (t, opts = {}) => new Paragraph({ children: [new TextRun({ text: t, size: 24, font: F, ...opts })], spacing: { before: 80, after: 80 } });
const blank = () => new Paragraph({ text: '' });
const box = (lines, color) => lines.map((l, i) => new Paragraph({
  children: [new TextRun({ text: l, size: 22, font: F, bold: i === 0 })],
  spacing: { before: i === 0 ? 160 : 40, after: i === lines.length - 1 ? 160 : 40 },
  indent: { left: 400, right: 400 }, shading: { type: ShadingType.CLEAR, fill: color },
}));

// 字幕番号（voice.txt の空行以外の行番号）→ 見出し
const HEADS = {
  1: '▼ フック（朝の食卓・名の変更許可申立書）', 12: '▼ 展開①：読めない名前', 28: '▼ 展開②：推薦入試の面接',
  39: '▼ 展開③：十五歳の申し立て', 51: '▼ 展開④：妻も知らない、あの夜', 63: '▼ 回想①：七百グラムに満たない命',
  79: '▼ 回想②：名前を呼ばれる子は、がんばる', 102: '▼ 回想③：白いカードに書いた名前', 129: '▼ 展開⑤：言えなかった理由',
  135: '▼ 展開⑥：十五年後の電話', 148: '▼ クライマックス：生まれた場所', 189: '▼ 沈黙', 190: '▼ 余韻①：変えるのは名乗りかた',
  208: '▼ 余韻②：春のホームルーム', 226: '▼ 余韻③：生徒手帳の奥', 234: '▼ 結び',
};

const raw = fs.readFileSync(VOICE, 'utf8').split('\n');
const children = [], vrew = [];
let n = 0;
for (const ln of raw) {
  const t = ln.replace(/\[[^\]]*\]\s*/g, '').replace(/\{[^}]*\}/g, '').trim();
  if (!t) { continue; }
  n += 1;
  if (HEADS[n]) { children.push(h2(HEADS[n])); if (vrew.length) vrew.push(''); }
  const strong = n === 1 || t.startsWith('——');
  children.push(body(t, strong ? { bold: true, size: 26 } : {}));
  vrew.push(t, '');
}

const doc = new Document({ sections: [{
  properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1080, bottom: 1080, left: 1260, right: 1260 } } },
  children: [
    blank(), blank(),
    new Paragraph({ children: [new TextRun({ text: '感動系YouTube台本（新冒頭ルール／5000字標準版）', size: 28, color: '888888', font: F })], alignment: AlignmentType.CENTER }),
    blank(),
    new Paragraph({ children: [new TextRun({ text: 'なまえの、理由', size: 44, bold: true, font: F })], alignment: AlignmentType.CENTER, spacing: { before: 200, after: 200 } }),
    new Paragraph({ children: [new TextRun({ text: 'バージョン：v2　　7人レビュー：4.6 / 5.0（自己採点）　　シリーズ第73作', size: 22, font: F, color: '444444' })], alignment: AlignmentType.CENTER }),
    blank(),
    h1('【冒頭の設計（新冒頭ルール）】'),
    ...box(['冒頭の設計',
      '① 衝撃の一言：「父さん。俺、名前、変えるから」',
      '② 時刻の明示：「朝の、七時五分」（七時は「しちじ」と読む）',
      '③ 二重の謎：「名前の本当の理由とは」＋「妻にさえ話していない、あの夜のこと」',
      '④ 先の予告：「十日後、十五年前に一度だけ会った看護師に息子の名前を呼ばれて、病院の廊下で泣く」',
      '⑤ 自己紹介（名前・年齢・仕事）はそのあと'], 'FFF9C4'),
    blank(),
    ...box(['モチーフ配置（3回）',
      '① 名前を呼ぶ声：看護師「名前を、たくさん呼ばれる子は、がんばるんです」',
      '② 同：クライマックス（十五年後、名乗る前に「きせきくん？」と呼ばれる）',
      '③ 同：余韻（毎朝「いってらっしゃい、輝星」と呼ぶ声）',
      '※ 白いネームカード：父の財布の奥（十五年）→ 息子の生徒手帳の奥へ'], 'FFF3E0'),
    blank(),
    ...box(['懐疑派への手当て',
      '・十五歳以上は本人が家庭裁判所に「名の変更」を申し立てられる（正当な事由が必要）',
      '・看護師が十五年後に覚えていた理由＝あれほど変わった名前だったから（＝父の願いそのもの）と本文で明示',
      '・推薦入試の不合格は「名前のせいだと息子が思っていた」にとどめ、断定しない',
      '・数字は丸める（七百グラムに満たない・二十六週・四か月・十五年）'], 'E8F4FF'),
    blank(),
    ...box(['読み方・間の指示',
      '「——しばらく、沈黙が続いた。」→4〜5秒の無音',
      '佐伯さんの「きせきくん！」→大きく、明るく、力強く',
      '七時は「しちじ」、NICUは「エヌアイシーユー」（voice.txt で読み指定済み）'], 'F0FFF0'),
    blank(),
    h1('【台本本文】'),
    ...children,
  ] }] });

(async () => {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  fs.writeFileSync(OUT_DOCX, await Packer.toBuffer(doc));
  fs.writeFileSync(OUT_TXT, vrew.join('\n'), 'utf8');
  const { execSync } = require('child_process');
  console.log('docx:', OUT_DOCX, '\ntxt:', OUT_TXT);
  console.log('wc -c:', execSync(`wc -c < "${OUT_TXT}"`).toString().trim(), '/ wc -m:', execSync(`LC_ALL=C.UTF-8 wc -m < "${OUT_TXT}"`).toString().trim());
})();
