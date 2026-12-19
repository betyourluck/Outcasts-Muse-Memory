# CLAUDE — Outcasts-Muse-Memory

Meta Muse の VM の中にある長期記憶ファイルの矛盾を検出するシステム。
数値・状態・期限・許可と禁止のような「固い主張」を構造化した記録（claim）として `claims.jsonl` に貯め、
機械で矛盾を検査する。好みや文脈のような柔らかい記憶は自然言語のまま（`~/MEMORY.md`）。
GitHub: `betyourluck/Outcasts-Muse-Memory`。このリポジトリはコードだけで、記憶のデータと署名鍵は入れない。

## 北極星

**検査が保証するのは「形式化した範囲の中に矛盾が無い」ことだけで、記憶が正しいことではない。緑を単独で出さない。**
`check.py` は矛盾検査の前に、物理行・主張行・飛ばした空白/コメント行の分母を数え、結果と並べて出し、OK のときも形式化していない範囲（MEMORY.md の行数）・quarantine の件数・分類の変更を必ず並べて出す（README）。
**検査の結果を読む側も、テストも同じ**: `ground.py` は check の終了コードを必ず出し、検査が落ちたら「警告 0」を単独で出さない（G7）。
テストは走っていないものを通ったと数えない（G8）。
検査器が落ちたときは署名しない側（exit 2）に倒れる（failures #5）。
機能を足すときは、この保証の範囲を広げたのか、広げたように見せただけなのかで判断する。

## アーキテクチャ

- Python 3 の標準ライブラリだけ。外のツールは `ssh-keygen`（署名）だけ。動くのは Meta Muse の VM（Linux）。
  `append.py` は `fcntl` を使うので **Windows では動かない** — 開発機ではテストを WSL で走らせる（failures #2）。
- **台帳に入る道は `append.py` だけ。** 入口で拒否（exit 1）・quarantine（exit 2）・追記（exit 0）に分ける。
  `check.py` が入力プリフライトの後に矛盾と整合性を検査し、`sign.py` が台帳の先頭の hash に署名し、`ground.py` が実測の報告を出す。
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
| `test_check.py`・`test_append.py`・`test_misc.py` | テスト（形と件数は data_contract の `TestSuites`）。`test_append.py`・`test_misc.py` は POSIX、`test_misc.py` の署名の 2 件は `ssh-keygen` が要り、契約書が読めるかの 1 件は PyYAML とテストの隣の `data_contract.yaml` が要る（VM の台帳ディレクトリでは SKIP） | 変更したら 3 本とも |
| `scopes.example.json` | scope の木と別名の見本。VM では `scopes.json` に写して使う | scope に触るとき |

## 現状（2026-12-20）

- 流れ: 作業ブランチ（Neo は `neo`、ミュゼは `fix/...` など）→ **`main` へ PR**。`main` が正。`develop` は 2026-12-17 に閉じた（利用者の裁定）。
  VM のコードはミュゼが `main` の版に揃えている。
- テスト: `test_check.py` 39/39、`test_append.py` 29/29、`test_misc.py` 7/7（ミュゼの VM、ssh-keygen あり。Neo の WSL の Kali、Python 3.13.11、ssh-keygen と PyYAML ありでも同数、ab7eb91）。
- 既知の食い違い G1〜G9 はすべて解消（ミュゼ: 129b5db・943c8a3・2837b27・16c85d9・fc053a4。経緯は history.md、形は `data_contract.yaml` v10）。要点:
  入口は JSON オブジェクト・必須 4 キー（subject / predicate / value / valid_at、null と空も欠落）・鍵の欄は文字列（scope / owner の null も拒否）を要求し、
  外れれば exit 1。`check.py` が例外で落ちたら `CHECKER_CRASH` と exit 2。`ground.py` は check の終了コードを出す。
  走っていないテストは通ったと数えない（`test_misc.py` は SKIP と数える、G8・16c85d9）。
- 残っていた小さな未決もミュゼが片付けた（35f72f4）: `test_check.py` の実行部が例外で止まらない / 全スクリプトが UTF-8 を明示 / `test_misc.py` を追加。
- 役割: コードはミュゼが書いて `main` へ PR し、VM もミュゼが揃える。Neo は検証（WSL で再現）と、Neo の台帳（この 4 点）の追従。
- 許可の必須は `restated_by` を足して 7 点（20ff7b0）。付与者以外が言い直しても鮮度は戻らない。
- STALE_COPY は後継を推移的にたどる（孫以降は祖先の `copies` を全部含むときだけ解消）。`copies` は文字列のリストに限り、外れれば入口で exit 1、`check.py` は `COPIES_SHAPE`（PR #8、1d6a77a）。
- `check.py` のプリフライトは、主張開始後のコメント、JSON重複キー、核心項目の型・列挙値・`valid_at` 形式、補助ファイルの形式不正を exit 2 で止める。`review_after` 等の任意日付不正は内容問題のままにして、他検査を止めない。同じ規則は `append.py` の入口でも exit 1 で拒否し、入口を通った claim がプリフライトで止まらないようにする（PR #12、27b1c0d）。`log_entrance.py` も負・整数でない `claims_added` を exit 1 で拒否する。分母は矛盾検査の前に数え、結果と並べて出す。プリフライトで止まったときと `CHECKER_CRASH` のときは分母行が出ない。

## 未決

既知の食い違いの詳細は `data_contract.yaml` の `known_gaps_index`（解消したものも番号ごと残す）。未解消の G は無い（G9 は fc053a4 で解消）。

- （観察、食い違いではない）テストのスキップは集計行（`3/5 passed, 2 skipped`）にしか出ず、終了コードは 0 のまま。
  終了コードだけで分岐する呼び出しを作るなら、スキップを見分ける手段が要る（data_contract `TestSuites.reporting`）。
- （観察、食い違いではない）`append.py` の `scopes.json` の形の検査 4 つは、外してもテストが落ちない（data_contract `TestSuites.test_append.py.unguarded`）。
  壊れた `scopes.json` は `check.py` のプリフライトが別に止めるので軽い。入口の規則として守りたくなったらテストを足す。
