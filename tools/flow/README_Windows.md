# Flow を Windows の Chrome で自動で回す

ログイン済みの Chrome を、Claude から Playwright で操作して
`prompts.json` の9本を Flow に投げ、出来た動画を `tools/flow/out/` に落とす。

## 一度だけやること（あなたの作業）

### 1. Claude にフォルダを共有する

Claude デスクトップアプリ → 設定 → Claude Code → Remote Control で、
作業用のフォルダ（例：`C:\Users\<名前>\flow`）を追加する。

- ホームフォルダそのもの・隠しフォルダの中は不可
- Windows は Claude アプリが古いとクラウドに共有できない → アプリを最新にする

### 2. Chrome を「操作できるモード」で起動する

PowerShell で（いつもの Chrome は先に全部閉じる）：

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" `
  --remote-debugging-port=9222 `
  --user-data-dir="C:\chrome-flow"
```

- `--user-data-dir` は**普段のプロフィールとは別の場所**にする。
  Chrome は普段のプロフィールだとこのモードを受け付けない（安全のための仕様）
- 開いた窓で **Google にログインし、labs.google/flow を一度開いて利用規約に同意**する
- 2回目からは同じコマンドで起動すればログインしたまま

## Claude がやること（自動）

1. `node -v` で Node.js の有無を確認（無ければ入れてよいか聞く）
2. 共有フォルダで `npm i playwright`（ブラウザのダウンロードはしない。あなたの Chrome を使う）
3. `node probe.js` で Flow の画面構造を調べて、入力欄と送信ボタンを特定
4. `node drive.js --only 1` で1本だけ試す → 動画を確認
5. 問題なければ `node drive.js` で残りを回す

## 途中で手が要る場面

- Google の再ログイン・本人確認が出たとき
- Flow のクレジットが足りないとき（Veo は1本ごとにクレジットを使う）
- 利用規約や新機能の案内ダイアログが出たとき
