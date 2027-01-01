# aruaru-factory：Claudeへの作業メモ

中高生向け「勉強・学生あるある」ショートを自動でつくって投稿する仕組み。返答はいつも日本語。

## 全体の流れ
1. 台本ストック `aruaru/stock/*.json`（Claudeが書く）
2. GitHub Actions（`.github/workflows/aruaru.yml`）が日・月・水・金の17:17（日本時間）に1本つくり、Releases に `aruaru.mp4` と `meta.json` を置く
3. 週1回のClaudeスケジュールタスクが、Releases の新しい動画を Metricool で YouTube ショートに予約投稿し、台本が少なければ補充する

## 週1タスクでやること（この順で）
0. **情報収集とふりかえり（ブラッシュアップ）** … 結果は `learnings.md` に追記（日付つき・短く）
   - 数字：Metricool の分析ツール（getAnalyticsAvailableMetrics → getAnalyticsDataByMetrics、network youtube）で、投稿済みショートの再生数・高評価・コメント・登録者の増減を見る。よかった回／だめだった回の「形式・テーマ・つかみ・長さ」の違いを1〜3行で書く
   - 流行：WebSearch で「中学生 高校生 流行語」「中高生 あるある」「今月の学校行事・テスト時期」「YouTube ショート 伸びる 最新」などを調べ、使えそうなテーマ・言い回しを3〜5個メモ（他人のネタ・キャラ・音源をそのまま使わない。出典URLを添える）
   - 反映：次に書く台本に、よかった型を多めに入れる。同じ型が3回続けて伸びなかったら、その型を1回休む
   - 仕組みの改善：動画の作りで直したい点が見つかったら、`aruaru/aruaru.py` などを小さく直す（1回に1〜2点まで）。直したら Actions を手動実行（gh api -X POST repos/yatoukousuke-hue/aruaru-factory/actions/workflows/aruaru.yml/dispatches -f ref=main）して成功を確かめる。失敗したら元に戻す
   - 改善の前後は learnings.md の「変えたこと」に書く（あとで効果を比べるため）
1. **投稿予約**：Releases のうち `posted.json` に載っていないものを古い順に見る。各 release の `aruaru.mp4` のダウンロードURL（公開URL）と `meta.json` を使い、Metricool（brand blogId 7501254）で予約する
   - providers は youtube（つながっていれば tiktok も）。youtubeData：type "short"、title は meta.title、madeForKids false、category "COMEDY"、isAiGeneratedContent false（声は合成音声だが実写風の合成映像ではない）
   - text は meta.description。時刻は直近の空いている日の 19:00（Asia/Tokyo）。1日1本まで
   - Metricool無料プランは「月20投稿まで（ネットワークごと）」。その月の予約がいっぱいなら翌月に回す
   - 予約できたら `posted.json` に tag を追記してコミット
   - Metricool にSNSがつながっていない・ログインが切れている場合は、予約せずに先生へ知らせる
2. **台本補充**：未使用の台本（`_used.json` に無いもの）が8本未満なら、10本書き足す（learnings.md の学びと流行メモを反映する）
   - ファイル名 `YYYY-MM-DD.json`（作った日付＋連番でもよい。既存と重ねない）
   - 書き方は `aruaru/aruaru.py` の PROMPT のルールに従う（形式5種ローテ：あるある／特徴／1秒クイズ／先生あるある／選手権、季節ネタ、hook_text、セリフ14字以内、オチをもう1段）
   - 過去の台本と topic を重ねない。誰かを傷つける・下品・危険・先生や親をバカにする内容は書かない
   - JSONとして読めるか `python -c "import json,glob;[json.load(open(f)) for f in glob.glob('aruaru/stock/*.json')]"` で確かめてからコミット
3. **点検**：直近の Actions が失敗していたら、ログを読んで直せるものは直す。直せないものは先生へ知らせる

## 守ること
- 対象は中高生（13歳以上）。「子ども向け」にはしない
- 声はVOICEVOX（クレジットは概要欄に自動で入る）。話者を変えるときは規約を確認
- 他人の動画・音楽・キャラクターは使わない
