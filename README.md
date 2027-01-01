# クラウド版あるある（Macを使わない仕組み）2027-01

## なぜ作り直したか
前の仕組みは「校舎のMacが起きている・VOICEVOX（2GB）が入っている・人が手で投稿する」の3つがそろわないと止まっていた。
新しい仕組みは、Macもスマホ操作もいらない。

## 流れ
1. 台本ストック（aruaru/stock/*.json）… Claudeがまとめて書く（サブスク内・API代なし）
2. GitHub Actions（無料）… 日・月・水・金の17:17に1本つくる
   - VOICEVOXはDockerで毎回起動（ダウンロードはGitHub側なので速い）
   - 自動チェック：長さ12〜59秒／画面が止まっていない／無音がない／声が入っている → NGなら1回作り直し、だめなら出さない
   - 音量をYouTubeの基準（−14 LUFS）にそろえる
   - カットの切り替わりをBGMの拍にそろえる、キャラと文字の動きは減衰ばね（v4）
   - できた動画は Releases に置く
3. Claudeの週1スケジュールタスク（日曜の夜）
   - Releases の新しい動画を、Metricool で YouTube ショートに予約投稿（19:00）
   - 台本ストックが少なければ補充して GitHub に入れる

## 最初に1回だけやること（先生）
- GitHub：公開リポジトリを1つ作る（例：aruaru-factory）。中身は空でよい
- Metricool：YouTubeチャンネルをつなぐ（https://app.metricool.com/brands/connections?blogId=7501254）
  ※無料プランは月20投稿まで（ネットワークごとに数える）
- Claudeの週1タスクを承認する

## 手で動かしたいとき
GitHub の Actions → aruaru → Run workflow
