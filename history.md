# history — 作業ログ（追記専用）

過去のエントリは、その時点の事実として書き換えない。現状は CLAUDE.md と data_contract.yaml が正。

## 2026-12-15 — リポジトリの作成、テストの追加、入口の assert の置き換え、台帳 4 点の起票

- 利用者がリポジトリを作った（cea37e7 Initial commit → 6087f98 コードと README → f8f27d8 `.gitignore` → 6b641f1 README に標準ライブラリだけと追記）。
  記憶のデータと署名鍵は入れていない。台帳は無かった。
- 利用者の説明: これは Meta Muse の VM の中の長期記憶ファイルの矛盾を検出するシステム。
- `test_check.py` を実行: 27/27。Windows の `python3` はストアのスタブで、`python`（3.13.12）で走った（failures #2）。
  テストの対象は `check.py` だけで、`append.py`・`sign.py`・`ground.py`・`log_entrance.py` には無いと分かった。
- `test_append.py` を書いた（20 件）。`append.py` は `fcntl` を使うので WSL の Kali（Python 3.13.11）で実行: 20/20。
  一度も赤を見ていないので、`append.py` にわざと 9 種類の誤りを入れて走らせ、9 種類とも検出されることを確かめた。
  その途中で、実行部が `AssertionError` 以外で止まる弱点を見つけ、`test_append.py` だけ直した（failures #3）。
- `append.py` の弱点を 2 つ再現した: 入口の検査が `assert` で `-O` / `PYTHONOPTIMIZE` で消える（failures #1）/
  `claims.jsonl` が無いと最初の追記が `FileNotFoundError`（G2）。
- 利用者の承認で `assert` 4 か所を `reject()`（exit 1）に置き換えた。先に `rejections_hold_under_python_optimize` で赤を見てから直した。
  `test_append.py` 21/21・`test_check.py` 27/27。終了コード 0 / 1 / 2 を docstring と README に書いた。コミット 1dc9866（main、push なし）。
- 台帳 4 点（CLAUDE.md・data_contract.yaml v0・failures.md・history.md）を起こした。`data_contract.yaml` はコード 1dc9866 からの書き起こし。
  書く途中で食い違いを 2 つ再現した: `append.py` が `check.py` の必須キーを確かめない（G1）/ `ground.py` と `check.py` の active の数え方が違う（G4）。
  README とコードの PermissionClaim の必須の違い（G3）はコードと README を読んで確かめた。G1〜G4 はどれも直していない。
- `neo` ブランチを切り、`develop` へ PR #1 を出した。ローカルの `main` は 2 コミット先のまま置く（利用者の指示）。
- ミュゼが PR #1 を VM で確かめて（27/27・21/21、データの混入なし）マージした（c955e87）。VM の `append.py` もマージ版に更新、
  台帳は 28 主張・有効 23・検査は緑（ミュゼの報告）。
- ミュゼが G1〜G4 を直して `develop` に直接コミットした（129b5db）。Neo が G1 に着手しかけたが、利用者の指示で止めた（ファイルは触っていない）。
  Neo の側で確かめたこと（WSL）: `subject` の無い claim は exit 1 で拒否 / `claims.jsonl` が無くても初回追記で exit 0、`check.py` は OK /
  `test_append.py` 23/23・`test_check.py` 27/27。新しく G5 を再現した: `subject` や `owner` が文字列でない claim が入ると
  `check.py` が `TypeError` で exit 1（署名してよい、と同じ数字）。また入口は `value: null` も拒否するので、`check.py` より厳しい。
- ミュゼの提案で、`known_gaps_index` を含む Neo の台帳は Neo が更新する。`data_contract.yaml` v1、CLAUDE.md の現状と未決をこの時点に合わせた。
