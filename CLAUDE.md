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
| `data_contract.yaml` | Claim の欄・入口の規則・hash の作り方・ファイル配置・終了コード・検査の種類・既知の食い違い（G1〜） | 形や終了コードに触るとき |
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

- テスト: `test_check.py` 27/27、`test_append.py` 21/21（WSL の Kali、Python 3.13.11）。
  `sign.py`・`ground.py`・`log_entrance.py` にテストは無い。
- `append.py` の入口の拒否を `assert` から明示の検査（exit 1）に置き換えた（1dc9866）。
- 台帳 4 点を起こした（この版）。`data_contract.yaml` v0 はコードからの書き起こしで、設計の意図はコードのコメントにある分しか写していない。

## 未決

既知の食い違いの詳細は `data_contract.yaml` の `known_gaps_index`。どれも直していない。

- **G1** `append.py` が `check.py` の必須 5 キー（id / subject / predicate / value / valid_at）を確かめない。1 件入ると以後 `check.py` は exit 2 で全検査が止まる（再現済み）。
- **G2** `claims.jsonl` が無いと `append.py` は `FileNotFoundError`。最初の 1 件の前に人手でファイルを作る必要がある（再現済み）。
- **G3** README の PermissionClaim の必須（8 点）とコード（6 点）が違う。README の中でも食い違う。どちらに揃えるかは Meta Muse の運用次第。
- **G4** `ground.py` と `check.py` で active の数え方が違う（壊れた supersedes の扱い。再現済み）。
- `test_check.py` の実行部は `AssertionError` 以外の例外で全体が止まる（failures #3）。
- `append.py`・`sign.py`・`ground.py`・`log_entrance.py` はファイルを encoding 未指定で読み書きする（`check.py` だけ UTF-8 を明示）。VM のロケールが UTF-8 でない場合の挙動は確かめていない。
