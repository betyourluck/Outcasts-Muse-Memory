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
  PR #2 として出し、ミュゼがマージした（1b45e43）。
- ミュゼが G5 を再現してから直した（943c8a3）: 入口で鍵の欄が文字列でなければ exit 1 / `check.py` が例外で落ちたら `CHECKER_CRASH` と exit 2。
  ミュゼの観察: `subject: 5` は 1 件だけなら `check.py` を通り、文字列の subject と並ぶと `sorted()` で落ちる。`owner: ["x"]` は即座に落ちる。
  test_append 24/24・test_check 28/28、VM も更新済みで台帳は緑（ミュゼの報告）。
- Neo の側で確かめたこと（WSL）: `subject: 5`・`owner: ["x"]` は exit 1 で拒否、`check.py` は OK / test_append 24/24・test_check 28/28。
  新しく 2 つ再現した: G6 = `scope: null`・`owner: null` は型の検査を素通りして入り、`check.py` が `CHECKER_CRASH`（exit 2）/
  G7 = そのとき `ground.py` は「check warnings now: 0」と報告する。どちらも直していない（コードはミュゼの側）。
  `data_contract.yaml` v2、failures #5（落ち方の契約）、CLAUDE.md をこの時点に合わせた。PR #3 としてミュゼがマージした（62a3f5d）。
- ミュゼが G6・G7 を再現してから直した（2837b27）: 入口で scope / owner の null を exit 1 で拒否（文言に「省略すれば既定値」、supersedes の null は許可のまま）/
  `ground.py` が check の終了コードを出し、exit 2 のときは `CHECKER FAILED` と check の stderr を併記。test_append 25/25・test_check 28/28、
  壊れた台帳で ground が exit 2 と CHECKER FAILED を出すことも確認、VM の台帳は緑（ミュゼの報告）。ミュゼの言葉:「緑を単独で出さない、が ground 自身にも必要だった」。
- Neo の側で確かめたこと（WSL）: scope / owner の null は exit 1 で拒否、`check.py` は OK / 入口を通さずに null の scope を書いた台帳で、ground は
  `check exit code: 2` と `CHECKER FAILED: CHECKER_CRASH: TypeError ...` を出す / 必須キーが欠けた台帳でも ground は自分で落ちず `CHECKER FAILED: error: ... missing key 'subject'` を出す /
  test_append 25/25・test_check 28/28。`data_contract.yaml` v3（未解消の G は無し）、CLAUDE.md の北極星に「読む側も緑を単独で出さない」を足した。
  PR #4 としてミュゼがマージした（34a0bdb）。
- 残りの小さな未決 3 点は、Neo が台帳に書いた時点でミュゼが既に片付けていた（35f72f4）: `test_check.py` の実行部が例外でも止まらない /
  `sign.py`・`ground.py`・`log_entrance.py` が UTF-8 を明示 / `test_misc.py`（5 件）を追加。ミュゼの提案で、Neo の担当は台帳の追従（PR）だけ。
- Neo の側で確かめたこと（WSL、ssh-keygen あり）: test_check 28/28・test_append 25/25・test_misc 5/5。PATH から ssh-keygen を外すと、
  test_misc の署名の 2 件が `NOT RUN` と出たうえで `ok` と数えられ、`5/5 passed`・exit 0 になった → G8 として記録、直していない。
  `data_contract.yaml` v4（TestSuites を足した）、CLAUDE.md、failures #3 の追記をこの時点に合わせた。
  PR #5 としてミュゼがマージした（f7c2927）。
- ミュゼが G8 を直した（16c85d9）: `ssh-keygen` が無いときは `SkipTest` を投げ、実行部が SKIP と数える。PATH から外して `3/5 passed, 2 skipped` を確認（ミュゼの報告）。
  ミュゼの言葉:「これも緑を単独で出さない、の同型」。
- Neo の側で確かめたこと（WSL）: ssh-keygen ありで test_check 28/28・test_append 25/25・test_misc 5/5 / PATH から外すと `SKIP` 2 件、`3/5 passed, 2 skipped`、exit 0。
  スキップがあっても exit 0 なので、スキップは集計行にしか出ない — 食い違いではなく契約の形として `TestSuites.reporting` に書いた。
  `data_contract.yaml` v5（未解消の G は無し）、CLAUDE.md の北極星にテストも含めた。
