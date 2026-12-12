# 第1話 Flow（Veo）用プロンプト 9本

Google Flow（labs.google/flow）に貼る用。Veo は英語プロンプトのほうが指示が通るので
**英語を貼り、日本語はねらいのメモ**として置いてある。

## 共通の設定

| 項目 | 値 |
|---|---|
| アスペクト比 | 16:9 |
| 1本の尺 | 8秒（Veo の既定）。足りない分は Extend で伸ばす |
| 画風 | チルトシフトのミニチュア・ジオラマ（`assets/ep1_mini/` の9枚と揃える） |
| 文字 | 入れない（Veo は日本語を正しく書けない。テロップは編集で乗せる） |
| 音 | 環境音のみ。セリフは入れない（ナレーションを後乗せするため） |

## 共通で末尾に付ける制約文

```
Style: tilt-shift miniature diorama photography, shot on a macro lens, shallow
depth of field with a sharp horizontal band across the middle, warm practical
lighting from the upper left, slightly oversaturated, visible film grain.
Camera: very slow push-in, almost static. No text, no captions, no signage with
legible letters, no logos, no modern objects. Ambient sound only, no dialogue,
no music.
```

---

## 1. フック：現代の焼き鳥

**ねらい**：0:00。炭火の上の串。脂が落ちて炎が立つ。「四つの謎」宣言の下敷き。

```
A miniature diorama of a tiny Japanese izakaya counter at night. Four skewers of
grilled chicken rest on a small charcoal grill; the coals pulse orange and a
thin ribbon of smoke rises and drifts. A drop of fat falls and a small flame
flares for an instant. Two tiny seated customers in dark clothes are silhouetted
against the glow. A red paper lantern hangs above, unlit characters.
```

## 2. 1960年の食卓

**ねらい**：謎①。年に800グラム。質素な卓に鶏肉がひと切れだけ。

```
A miniature diorama of a modest 1960s Japanese room seen from above at a low
angle. A low wooden table holds a bowl of white rice, a small dish of pickles,
and a single thin slice of chicken on a plate by itself. Late afternoon light
falls through a paper shoji screen and slowly brightens. A thin wisp of steam
rises from the rice. Nobody is in the room.
```

## 3. 江戸：野鳥は焼く／鶏は炒る

**ねらい**：謎②。料理本の「鶏は焼くな」。左右の対比を1カットで。

```
A miniature diorama split into two halves on the same wooden floor. On the left,
a small clay charcoal brazier grills a tiny wild bird on a skewer, smoke curling
up. On the right, a tiny iron pot simmers on a clay stove, lid ajar, steam
puffing out. Between them an old Japanese woodblock-printed book lies open, its
pages blank. Warm firelight flickers on the left, pale steam light on the right.
```

## 4. 明治の鳥屋

**ねらい**：鶏がまだ高かった時代。店先に吊られた鳥と、高い値札。

```
A miniature diorama of a small Meiji-era Japanese poultry shop at dusk. Dressed
birds hang in a row from a wooden beam above the counter. A tiny shopkeeper in a
dark apron stands behind the counter; a tiny customer in a kimono hesitates in
front of it and does not step closer. Wooden price tags swing gently, blank. The
sky behind the shop deepens from orange to blue.
```

## 5. 675年の禁令（五畜）

**ねらい**：謎③。天武天皇の詔。牛・馬・犬・猿・鶏の五つ。鶏だけ赤丸。

```
A miniature diorama: a long paper scroll unrolled across a dark lacquered floor.
Five small carved wooden animal figures stand in a line on the scroll — an ox, a
horse, a dog, a monkey, and a rooster. The camera glides slowly along the line
from the ox to the rooster and stops on the rooster. A soft circle of red light
grows around the rooster. The scroll is blank, no writing. Candlelight from the
upper left, dust motes in the air.
```

## 6. 朝を呼ぶ鶏

**ねらい**：時を告げる鳥・神の鳥。食べ物ではなかった。

```
A miniature diorama of terraced rice paddies before dawn, mist lying in the
lower fields. A single rooster stands on a wooden fence post in the foreground,
its comb bright red. It lifts its head and crows; the mist stirs. Behind the
paddies a tiny vermilion shrine gate stands on the hillside. The sky shifts from
deep blue to pale gold during the shot.
```

## 7. 平安の宴の鳥焼物

**ねらい**：焼かれていたのは雉・鴨・鶉。鶏ではない。

```
A miniature diorama of a Heian-era banquet setting on a dark polished floor. A
vermilion lacquered tray holds a small grilled wild bird, a pheasant, beside two
tiny cups. Three more trays recede into the background, each with a different
small bird. The camera drifts slowly over the first tray. Steam rises faintly.
Oil lamps burn out of frame to the upper left, their light wavering.
```

## 8. 明治の屋台

**ねらい**：謎④。捨てられるものから始まった屋台の焼き鳥。

```
A miniature diorama of a narrow Meiji-era Japanese street at night. A small food
cart with a cloth curtain stands at the corner; a tiny vendor fans a charcoal
grill and smoke pours sideways down the street. Three tiny standing customers
crowd around the cart. A gas street lamp casts a pool of pale light; the rest of
the street is dark. Moths circle the lamp.
```

## 9. 縄文から弥生へ

**ねらい**：締め。鶏は海をこえてきた。

```
A miniature diorama of a dark beach at night. A driftwood bonfire burns on the
sand in the foreground, embers lifting. Out on the water a small wooden boat
with a single square sail moves slowly from right to left, tiny figures aboard.
Starlight on the water. The camera holds almost still as the boat crosses.
```

---

## Flow での進め方（手でやる場合）

1. `labs.google/flow` → New project
2. 画風を既存の9枚に合わせたいときは **Frames to Video**：`assets/ep1_mini/0X_*.png`
   を最初のフレームに入れて、上のプロンプトの動きの部分だけ書く。これがいちばんブレない
3. 一から作るときは **Text to Video**。上のプロンプト＋共通制約文を貼る
4. 8秒で足りないカットは **Extend**（カット1・5・9は12〜16秒ほしい）
5. 出力は 1080p でダウンロード → `assets/ep1_flow/` に置く
