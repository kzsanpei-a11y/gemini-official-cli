# Gemini公式CLIスキル（gemini_official_cli）

Google公式の gemini-api-cli（google-gemini/gemini-api-cli、Apache-2.0、実験的扱い）を、このマシン単独で使える形に組み込んだスキル。2026-11-26に本人の方針決定（Windows PCの不調のため、自分の端末ではなくこの端末で単独使用し、スキルに組み込む）で構築した。

## 仕組み（キーの扱い）

- 公式CLI本体：`~/workspace/tools/bin/gemini-api`（v0.5.0導入済み）。
- CLIはキーそのものを必要とするが、このマシンではキーをファイル・環境変数・チャットに置かない。代わりに橋渡し（ブリッジ）を使う。
  - ラッパー `bin/gemini-official` が、ローカルブリッジ `bin/gemini_bridge.py`（127.0.0.1:8799、未起動なら自動起動）を経由してCLIを実行する。
  - ブリッジは各リクエストを generativelanguage.googleapis.com へ組み直し、custom.gemini と同じ安全な資格情報フロー（dynamic_credentials のサロゲート方式）で送る。本物のキーはこのマシンのどこにも現れない。
  - CLI側にはダミーのキーを渡す。ブリッジが本物の資格情報ヘッダーに差し替える。
- 前提：custom.gemini の資格情報登録が有効なこと。ブリッジは登録名 custom.gemini を使う。

## 使い方

```
bin/gemini-official generate -m gemini-flash-latest "プロンプト"
bin/gemini-official analyze -i ファイル.pdf "質問"
bin/gemini-official models --all
```

- 主なコマンド：generate（文章生成）、analyze（PDF・画像・音声などの解析）、image、tts、music、video、models。
- モデル：このキーのプロジェクトでは gemini-2.5-flash は404になる。生成は gemini-flash-latest か Gemini 3系を使う（custom.gemini と同じ事情）。
- `--dry-run` で、認証情報なしにリクエストの形だけを確認できる。

## 運用ルール

- Geminiの生成物は下書き・未検証として扱い、統括の照合を経てから成果物に使う（従来どおり）。
- キーを平文で置く設定（gemini-api configure での config.yaml 保存）は、このマシンでは使わない。
- ブリッジプロセスはVMの再起動で消えるが、ラッパーが次回実行時に自動で立て直す。
- 障害切り分け：CLIが「stream ended before [DONE]」等の接続エラーを返したら、ブリッジのログ /tmp/gemini_bridge.log を確認する。過去の原因は、Goクライアントが付ける gzip 指定（Accept-Encoding）をGoogleへ転送してしまったこと（ブリッジ側で除去済み）。

## 経緯

- 2026-11-26：Xの投稿（@ery_treasure）で紹介された公式CLIへ、本人の指示で入れ替えを開始。当初は本人のWindows PCへ入れる方針だったが、PCの不調のため、この端末で単独使用する形に変更された。
- 自作ヘルパー（custom.gemini の bin/gemini_api.py）は、資格情報の登録先として引き続き土台になる。呼び出しの表側は本スキルの公式CLIに寄せる。
