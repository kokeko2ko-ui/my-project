const { Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ShadingType } = require('docx');
const fs = require('fs');
const path = require('path');

const OUT_DIR = process.argv[2] || '/mnt/user-data/outputs';
const OUT_DOCX = path.join(OUT_DIR, '台本_背広の、どんぐり_v2.docx');
const OUT_TXT  = path.join(OUT_DIR, 'Vrew用_背広の、どんぐり_v2_ナレーション.txt');
const VOICE = path.join(__dirname, 'video/72_donguri/voice.txt');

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
  1: '▼ フック（駅のホーム・転がり出たどんぐり）', 11: '▼ 展開①：席は、ないんだ', 25: '▼ 展開②：反対方向の、二駅',
  39: '▼ 展開③：最初のどんぐり', 50: '▼ 展開④：増えていく、ポケットの中身', 73: '▼ 展開⑤：何ができたんですか',
  92: '▼ 展開⑥：夜中の、小さな背中', 103: '▼ 回想：六年前の、パパどんぐり', 117: '▼ 発覚：辞典の、ぐるぐる丸',
  143: '▼ 展開⑦：嘘をつきあう、三週間', 150: '▼ クライマックス：最後の朝', 177: '▼ 告白：家族のテーブル',
  207: '▼ 余韻：新しい作業着の、胸ポケット', 229: '▼ 結び',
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
    new Paragraph({ children: [new TextRun({ text: '背広の、どんぐり', size: 44, bold: true, font: F })], alignment: AlignmentType.CENTER, spacing: { before: 200, after: 200 } }),
    new Paragraph({ children: [new TextRun({ text: 'バージョン：v2　　7人レビュー：4.6 / 5.0（自己採点）　　シリーズ第72作', size: 22, font: F, color: '444444' })], alignment: AlignmentType.CENTER }),
    blank(),
    h1('【冒頭の設計（新冒頭ルール）】'),
    ...box(['冒頭の設計',
      '① 衝撃の一言（音）：「ころん。」内ポケットから覚えのないどんぐりが転がり出る',
      '② 時刻の明示：「朝の、七時四十分」（七時は「しちじ」と読む）',
      '③ 二重の謎：「誰が入れたのか」＋「会社に行く必要のない人間なのに、なぜ背広で駅にいるのか」',
      '④ 先の予告：「六週間後、最後の朝に、公園のベンチで声をあげて泣く」',
      '⑤ 自己紹介（名前・年齢・仕事）はそのあと'], 'FFF9C4'),
    blank(),
    ...box(['モチーフ配置（3回）',
      '① どんぐり：フック（つやつやの新しいどんぐり）',
      '② パパどんぐり：回想とクライマックス（六年前に描いた顔の、色あせたどんぐり）',
      '③ 余韻：父が娘のポケットへ、新しいどんぐりを返す',
      '※ 仕草「ポケットの上を、とん、とん」も3回（入学の春／夜中の芽衣／公園の父）'], 'FFF3E0'),
    blank(),
    ...box(['懐疑派への手当て',
      '・娘が知った経路：玄関に置き忘れた離職票の封筒→漢字辞典→国語辞典（4年生で辞典の引き方を習う）',
      '・中身が「その日に必要なもの」だった理由：寒波は天気予報、靴擦れは帰宅後の靴下で見える',
      '・再就職は給料が下がった現実的な着地（奇跡にしない）',
      '・数字は丸める（四十四歳・二十年・六週間・五百円）'], 'E8F4FF'),
    blank(),
    ...box(['読み方・間の指示',
      '「——しばらく、沈黙が続いた。」→4〜5秒の無音',
      '芽衣の手紙とセリフ→ひらがなの、たどたどしい間で',
      '七時は全て「しちじ」（動画用 voice.txt では 七時{しちじ} で指定）'], 'F0FFF0'),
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
