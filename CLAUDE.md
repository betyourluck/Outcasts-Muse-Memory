# CLAUDE — Outcasts-Muse-Memory

Meta Muse の VM の中にある長期記憶ファイルの矛盾を検出するシステム。
数値・状態・期限・許可と禁止のような「固い主張」を構造化した記録（claim）として `claims.jsonl` に貯め、
機械で矛盾を検査する。好みや文脈のような柔らかい記憶は自然言語のまま（`~/MEMORY.md`）。
GitHub: `betyourluck/Outcasts-Muse-Memory`。このリポジトリはコードだけで、記憶のデータと署名鍵は入れない。

## 北極星

**検査が保証するのは「形式化した範囲の中に矛盾が無い」ことだけで、記憶が正しいことではない。緑を単独で出さない。**
`check.py` は OK のときも、形式化していない範囲（MEMORY.md の行数）・quarantine の件数・分類の変更を必ず並べて出す（README）。
機能を足すときは、この保証の範囲を広げたのか、広げたように見せただけなのかで判断する。

## アーキテクチャ

- Python 3 の標準ライブラリだけ。外のツールは `ssh-keygen`（署名）だけ。動くのは Meta Muse の VM（Linux）。
  `append.py` は `fcntl` を使うので **Windows では動かない** — 開発機ではテストを WSL で走らせる（failures #2）。
- **台帳に入る道は `append.py` だけ。** 入口で拒否（exit 1）・quarantine（exit 2）・追記（exit 0）に分ける。
  `check.py` が矛盾と整合性を検査し、`sign.py` が台帳の先頭の hash に署名し、`ground.py` が実測の報告を出す。
- 終了コードは cron が数字で分岐する契約。形と意味は `data_contract.yaml` の `ExitCodes`・`CheckProblems`。

## 掟

- **実装の前に調べる。** data_contract・既存コード・テストを読み、調べるだけのターンを 1 回置いてから書く。
- **名詞・型・終了コードは `data_contract.yaml` が正本。** コードより先にそこを変える。
- **バグは直す前に再現するテストを書き、赤 → 緑を見てから完了とする。** 一度も赤を見ていないテストは、わざと壊して捕まるかを確かめる。
- **撤去・改名したら、その名前と値で全台帳（CLAUDE.md / data_contract.yaml / README.md / doc comment / `scopes.example.json` の comment）を grep して回収する。**
  機能が着地したら「どの台帳に書いたか」を数える。
- **記憶のデータ（`claims.jsonl` ほか）・`scopes.json`・`keys/` は絶対にコミットしない**（`.gitignore`）。
  テストは一時ディレクトリに台帳を作って閉じる。
- **入口の検査に `assert` を使わない。** `python3 -O` / `PYTHONOPTIMIZE` で消える（failures #1）。
- **このファイルはルーター。** 「これを読まないと現状が分からないか」で判断し、分かるものは外へ出す。
  作業の経緯は history.md、名詞と契約は data_contract.yaml、罠は failures.md。

## 台帳（どこに何が書いてあるか）

| ファイル | 中身 | いつ読むか |
|---|---|---|
| `CLAUDE.md` | 北極星・掟・台帳の地図・現状の要点 | 毎回 |
| `data_contract.yaml` | Claim の欄・入口の規則・hash の作り方・ファイル配置・終了コード・検査の種類・既知の食い違い（G1〜、解消済みも残す） | 形や終了コードに触るとき |
| `failures.md` | 踏んだ罠（症状 → 真因 → 処方 → 一般化） | 同じ形の問題に当たったとき |
| `history.md` | 作業ログ（追記専用） | 経緯を知りたいとき |
| `README.md`・`LICENSE` | 外向けの説明（英語）と MIT | 機能や形を変えたら直す |
| `append.py` | 台帳への唯一の入口 | — |
| `check.py` | 矛盾と整合性の検査 | — |
| `sign.py` | 署名（`sign`）と検証（`verify`、既定） | — |
| `ground.py` | 実測の報告 | — |
| `log_entrance.py` | 入口の痕跡（記録を閉じるたびに追加した件数を残す） | — |
| `test_check.py`・`test_append.py` | テスト。`python3 test_check.py` / `python3 test_append.py`。`test_append.py` は POSIX だけ | 変更したら両方 |
| `scopes.example.json` | scope の木と別名の見本。VM では `scopes.json` に写して使う | scope に触るとき |

## 現状（2026-12-15）

- 流れ: 作業ブランチ（Neo は `neo`）→ `develop` へ PR → `main`。コードの修正はミュゼも `develop` に直接入れる。
  VM の `append.py` はミュゼが `develop` の版に揃えている。
- テスト: `test_check.py` 28/28、`test_append.py` 24/24（WSL の Kali、Python 3.13.11。ミュゼの VM でも同数）。
  `sign.py`・`ground.py`・`log_entrance.py` にテストは無い。
- `append.py` の入口の拒否を `assert` から明示の検査（exit 1）に置き換えた（1dc9866）。
- G1〜G4 はミュゼが解消した（129b5db）。入口で必須 4 キー（subject / predicate / value / valid_at）を要求、`claims.jsonl` が無くても初回追記、
  README の許可の必須を 6 点に統一、`ground.py` の active を `check.py` と同じ規則に。`append.py` は UTF-8 を明示。
- G5 もミュゼが解消した（943c8a3）。入口で鍵の欄（subject / predicate / scope / owner / id / supersedes / valid_at）が文字列でなければ拒否、
  `check.py` は例外で落ちたら `CHECKER_CRASH` と exit 2（署名しない側）。**落ち方も契約に入れる**（failures #5）。
- `data_contract.yaml` v2。v0 はコード 1dc9866 からの書き起こしで、設計の意図はコードのコメントにある分しか写していない。

## 未決

既知の食い違いの詳細は `data_contract.yaml` の `known_gaps_index`（解消したものも番号ごと残す）。

- **G6** 型の検査は null を除外するので、`scope: null` / `owner: null` の claim が入口を通る。同じ subject/predicate に `''` / `'shared'` の claim があると
  `check.py` が `CHECKER_CRASH`（exit 2）で落ちる。署名はされないが、1 件の書き損じで検査全体が止まる形は G1 と同じ（943c8a3 の上で再現）。
- **G7** `ground.py` は `check.py` の stdout だけを数え、終了コードと stderr を見ない。`check.py` が落ちても「check warnings now: 0」と報告する（再現）。
- `test_check.py` の実行部は `AssertionError` 以外の例外で全体が止まる（failures #3）。
- `sign.py`・`ground.py`・`log_entrance.py` はファイルを encoding 未指定で読み書きする。VM のロケールが UTF-8 でない場合の挙動は確かめていない。
