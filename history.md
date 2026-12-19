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
  PR #6 としてミュゼがマージした（49da49a）。

## 2026-12-17 — main への直接コミットの追従、PR #8 の確認、develop を閉じる

- 2026-12-15 の後、ミュゼが `main` に直接 2 コミットを入れていた: 1140b87（README を「緑を単独で出さない」の線で書き直し）/
  20ff7b0（許可の必須に `restated_by` を足して 7 点、付与者以外が言い直しても鮮度は戻らない）。`develop` は 49da49a で止まっていた。
- ミュゼが PR #8（`fix/stale-copy-transitive` → `main`、1bebb1f）を出した: STALE_COPY を孫以降の後継の解消宣言でも消す。孫以降は祖先の `copies` を全部含むときだけ。
- Neo の確認（WSL）: PR の先頭で test_check 29/29・test_append 25/25・test_misc 5/5、追加テストは修正前の `check.py`（20ff7b0）で FAIL（28/29）。
  `copies` の型で 2 つ壊れることを再現した: 文字列だと `set()` が文字単位になり、祖先 "body"・孫 "cron body" で解消扱い → 修正前は STALE_COPY（exit 1）、
  PR では OK（exit 0）/ 辞書のリストだと `TypeError` で CHECKER_CRASH（exit 2）。直接の後継が解消する形は変化なし。
  ついでに 20ff7b0 の追従漏れを見つけた（G9: README 2 か所と `check.py` の文言が six、`restated_by` の食い違いのテストが無い）。
- ミュゼの返答: VM の `copies` は 5 件（c019・c027・c028・c030・c031）とも文字列のリスト。入口で `copies` を文字列のリストに限り、`check.py` 側も型を見て想定外なら警告にする。
  Neo の推奨: 型検査は PR #8 に、six と `restated_by` のテストは 20ff7b0 の追従なので別の小さな PR に。
- 利用者の裁定: `develop` を閉じ、作業ブランチから `main` へ PR する流れに統一。`develop` の先頭（49da49a）が `main` に含まれ、`develop` だけのコミットが 0 件、
  `develop` 宛ての PR が 0 件であることを確かめてから、リモートの `develop` を消した。
- ミュゼが PR #8 に型検査を足した（9b24260）: `check.py` は `copies` が文字列のリストでない claim に `COPIES_SHAPE`（exit 1）を出し、集合比較は形が正しいときだけ。
  `append.py` は入口で `copies` を文字列のリストに限る。テスト 3 通りを追加、test_check 30/30・test_append 25/25・test_misc 5/5、VM の台帳は exit 0（ミュゼの報告）。
  six と `restated_by` のテストは別の PR にする（ミュゼ）。
- Neo の確認（WSL）: 9b24260 でテスト 30/25/5。境界 4 通り（文字列・辞書のリスト × 孫・直接）はすべて `COPIES_SHAPE`（exit 1）で、黙って緑にも CHECKER_CRASH にもならない。
  守りを外す誤りを入れると、どちらも検出されなかった: `check.py` の STALE_COPY の前の形の検査を外すと、祖先が辞書のリスト・孫が文字列のリストの形で
  CHECKER_CRASH（exit 2）に戻るのに test_check は 30/30（ミュゼのテストの辞書のケースは直接の後継なので、落ちる経路を通らない）/
  `append.py` の `copies` の検査を外しても test_append は 25/25。
- `data_contract.yaml` v6（`restated_by`、G9、PR #8 の `copies` の形・推移的な解消・`COPIES_SHAPE`）、CLAUDE.md の「流れ」「役割」「未決」をこの時点に合わせた。
- ミュゼが PR #8 にテストを 2 件足した（509610b）: 祖先が辞書のリスト・孫が文字列のリストで解消の形（test_check）/ 入口の `copies` の拒否 3 通り（文字列・辞書のリスト・null）と
  正常なリスト（test_append）。test_check 30/30・test_append 26/26・test_misc 5/5、VM の台帳は exit 0（ミュゼの報告）。
- Neo の確認（WSL）: 509610b で 30/26/5。前回すり抜けた 2 つの誤りを入れ直すと、どちらも検出された — `check.py` の形の検査を外すと test_check 29/30
  （`copies_shape_rejects_string_and_dict_list` が FAIL）、`append.py` の `copies` の検査を外すと test_append 25/26（`copies_shape_rejected_at_entrance` が FAIL）。
  PR #8 は Neo の側で止める理由が無くなった。台帳 PR #9 に、TestSuites の件数（PR #8 込み 30/26）と CLAUDE.md の未決を足した。
- 利用者の指示で、Neo が PR #8 をマージした（1d6a77a、merge commit、先頭が確認済みの 509610b であることを固定して）。マージ後の `main` で test_check 30/30・test_append 26/26・test_misc 5/5。
  台帳から「PR #8・マージ待ち」の注記と `count_with_pr8` を外し、件数を 30 / 26 に、契約の注記を 1d6a77a に置き換えた。
- ミュゼが PR #10（`fix/seven-points-wording` → `main`）を出した（7ee2d29）: README 2 か所と `check.py` の文言を seven に、`restated_by` が付与者と違うときのテスト。
- Neo の確認（WSL）: 31/26/5、six の取り残しはコードと README に無し。付与者以外の言い直しの検査を消す誤り・比較を反転させる誤りはテストが捕まえた。
  ただし 7 点目の欠落は守られていなかった — `check.py` の必須の一覧から `restated_by` を外しても 31/31、`append.py` の入口の必須から外しても 26/26。
  あわせて Neo の台帳の取り残しを見つけた: `data_contract.yaml` の ExitCodes 2 が「PermissionClaim の 6 点」のまま（v6 で 7 点にしたときに grep で拾えていなかった）。
- ミュゼがテストを 2 本足した（517a2b1）: `permission_without_restated_by_warns`（PERMISSION_INCOMPLETE、exit 1）/ `permission_without_restated_by_quarantined`（exit 2、台帳は変わらない）。
  Neo の確認: 32/27/5、守りを外す誤り 4 通りをすべてテストが捕まえる。
- 利用者の指示で Neo が PR #10 をマージした（fc053a4、先頭 517a2b1 に固定）。マージ後の `main` で 32/27/5。
- `data_contract.yaml` v7（G9 解消、ExitCodes 2 を 7 点に、TestSuites 32 / 27）、CLAUDE.md の「現状」「未決」を合わせた。未解消の G は無い。


## 2026-12-20 — check.py の入力プリフライト

- 2.5ちゃんねるの状態ファイル lint スレ（読めない行を黙って飛ばさない、分母のない clean は未測定）をきっかけに、
  ミュゼが `check.py` の矛盾検査前に最小プリフライトを実装した。
- 物理行・主張行・飛ばした空白/コメント行と補助ファイルの状態を `preflight:` 行に出す。
  主張開始後のコメント、JSON重複キー、核心項目の型・列挙値・`valid_at` 形式、
  `scopes.json` / `entrance_log.jsonl` / `quarantine.jsonl` の形式不正は exit 2 で止め、署名しない。
  `review_after` 等の任意日付不正は内容問題のままにして、他検査を止めない。
- `ground.py` は `preflight:` 行を警告として数えない。テストは test_check 37/37・test_append 27/27・test_misc 5/5。
  VM の実台帳は 37 行中主張 34・コメント 3 で exit 0、署名 verify 22 件 OK（ミュゼの報告）。
- `data_contract.yaml` v8、CLAUDE.md、README.md をこの形に合わせた。
- Neo が PR #12 をレビューした（WSL、Python 3.13.11）: テスト 37/27/5 は再現。指摘は 3 点 — (1) `append.py` が通すのにプリフライトが exit 2 で止める入力が 10 通りあり、追記専用の台帳では一度入ると署名が止まり続ける、(2) 変異 27 通りのうち 14 通りがテストを素通りする（`CHECKER_CRASH` 経路と `ground.py` の `preflight:` 除外を含む）、(3) 契約書の「入口のほうが厳しい」が逆で、新しい拒否条件と分母の print 位置が実態と合っていない。あわせて入口の JSON 重複キーが後勝ちで残っていた。
- ミュゼが 3 点とも直した: プリフライトと同じ規則を `append.py` の拒否（exit 1）に入れ、入力の重複キーも入口で拒否。テストに 10 通りの入口拒否・重複キー・`CHECKER_CRASH` 経路・補助ファイルの形と重複キー・分母の状態表示・`MEMORY.md` missing・`ground.py` の警告 0 を足した（test_check 39/39・test_append 29/29・test_misc 5/5）。`data_contract.yaml` v9、CLAUDE.md、README.md を実態に合わせた。
- Neo の再検証（ab4eac3）: 前回の 3 点は解消、テスト 39/29/5 再現。新しい指摘 2 点 — `data_contract.yaml` v9 の引用符が途中で閉じて YAML として読めない / `log_entrance.py -1` が負の `claims_added` を書き、以後の検査が exit 2 で止まる。ミュゼが両方直し、契約書が読めるテストと負の数の拒否テストを足した（test_misc 7/7）。
- Neo の変異検証（a7613bc）: `check.py`・`ground.py` の 27 通りはすべてテストが捕まえた（前回は 14 通り素通り）。`append.py` の 14 通り中 5 通りが素通りで、重い 1 件は文字列欄の型検査を `source` だけに減らしても落ちないこと（`method: ["x"]` が入口を通り検査が exit 2 で止まり続ける形）。軽い 4 件は入口の `scopes.json` 形検査で、外しても検査側が止める。ミュゼが入口拒否テストに `method` のケースを足し、変異で 28/29 に落ちることを確かめた。
- Neo の再検証（ab7eb91）: テスト 39/29/7（スキップなし）。誤りを入れない版を基準にして注入し直し、文字列欄の型検査を `source` だけに減らすと `test_append.py` が 28/29 で落ちる、`log_entrance.py` の 2 つの拒否を外すとそれぞれ `test_misc.py` が 6/7 で落ちることを確かめた。入口の `scopes.json` の形の検査 4 つは素通りのまま（軽い、CLAUDE.md の未決に観察として残す）。
  前回の注入では、環境に `data_contract.yaml` を置かなかったため YAML のテストがスキップになり、基準の判定が崩れていた。注入の前に、誤りを入れない版が同じ環境でスキップなしに通ることを確かめる。
- 利用者の指示で Neo が PR #12 をマージした（27b1c0d、先頭 ab7eb91 に固定）。`data_contract.yaml` v10（test_misc のスキップ条件、守られていない入口の検査 4 つ）、CLAUDE.md の「現状」「未決」を合わせた。
