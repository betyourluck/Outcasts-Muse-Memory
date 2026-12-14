# failures — 罠台帳

同じ形の問題に二度目に当たったときに読む。1 件ずつ「症状 → 真因 → 処方 → 一般化」で書く。
番号は振り直さない。撤去した機構に関する項目も消さず、末尾に「撤去済み」と追記する。

書く形:

```
## #N 見出し（日付）

- **症状**: 何が起きたか。観測したことだけ。
- **真因**: なぜ起きたか。確かめた方法も書く。確かめていなければ「推定」と書く。
- **処方**: 何をして直したか。直ったことをどう確かめたか。
- **一般化**: 次に同じ形に当たったときに効く教え。
```

## #1 入口の検査を assert で書くと、python3 -O で黙って消える（2026-12-15）

- **症状**: 既に `c001` がある台帳に、`id: "c001"`・`evidence_grade: "rumor"` の claim を `python3 -O append.py` で渡すと、
  `appended c001` と出て exit 0 で追記された。`PYTHONOPTIMIZE=1` を環境に置き、コマンドに `-O` を付けない場合も同じ
  （`verdict: "maybe"` も通った）。重複は後から `check.py` が DUPLICATE_ID（exit 3）で見つけたが、列挙値の不正は入口でしか検査していない。
- **真因**: `append.py` の 4 つの検査（hash 欄の持ち込み・verdict・evidence_grade・id の重複）が `assert` 文だった。
  Python は最適化モードで `assert` をコードから取り除く。WSL の Kali（Python 3.13.11）で再現して確かめた。
  quarantine に回す判定（scope・PermissionClaim・DecisionClaim）は `if` 文なので影響を受けていなかった。
- **処方**: `reject()`（stderr に `rejected: ...`、exit 1、何も書かない）に置き換えた（1dc9866）。先に
  `test_append.py` の `rejections_hold_under_python_optimize` を書いて赤（重複が exit 0 で入る）を見てから直し、緑を確かめた。
- **一般化**: 入力の検査・契約の強制に `assert` を使わない。`assert` は「ここに来たら自分のコードの誤り」という内部の不変条件だけに使う。
  VM の環境変数は自分で決められないので、`PYTHONOPTIMIZE` が付いても壊れない書き方にする。

## #2 Windows の開発機では python3 も append.py も動かない（2026-12-15）

- **症状**: README どおり `python3 test_check.py` を実行すると、`python3` は `Python` とだけ出して失敗した。
  `python`（3.13.12）では動いた。`append.py` は Windows の `python` では `fcntl` が無く読み込みで落ちる。
- **真因**: `python3` は Windows ストアへ案内するためのスタブ（`%LOCALAPPDATA%\Microsoft\WindowsApps\python3`）で、Python 本体ではない。
  `fcntl` は POSIX 専用の標準ライブラリで、Windows には存在しない。
- **処方**: 本番は Meta Muse の VM（Linux）なのでコードは変えない。開発機では WSL（`kali-linux`、Python 3.13.11）でテストを走らせる。
  `test_append.py` は `fcntl` が無いと `NOT RUN` と出して exit 2 で終わる（緑に見せない）。
- **一般化**: テストは本番と同じ OS の系統で走らせる。走らせられない環境では「通った」ではなく「走らなかった」と、緑と区別できる形で出す。

## #3 テストの実行部が AssertionError だけを受け止めていると、1 件の例外で残りが走らない（2026-12-15）

- **症状**: `append.py` にわざと誤り（`filled_by` の既定値を入れない）を入れて `test_append.py` を走らせると、
  `KeyError: 'filled_by'` のトレースバックで実行が止まり、残りのテストと集計行（`N/M passed`）が出なかった。
- **真因**: `main()` が `except AssertionError` だけを捕まえていた。テストの中で `assert` の前に例外が出ると、ループごと抜ける。
  この形は `test_check.py` から写したもので、`test_check.py` にも同じ弱点がある。
- **処方**: `test_append.py` は `except Exception` も失敗として数えるようにした。同じ誤りで `19/20 passed` と出ることを確かめた。
  **`test_check.py` はまだ直していない。** → ミュゼが 35f72f4 で同じ形に直した（追記 2026-12-15）。
- **一般化**: テストの実行部は、テストが落ちる理由を選ばない。予期しない例外も 1 件の失敗として数え、最後まで走らせて集計を出す。

## #4 Git Bash から wsl に /mnt/... の道を渡すと、MSYS が道を書き換えて見つからない（2026-12-15）

- **症状**: Git Bash で `wsl -d kali-linux --cd /mnt/d/Github/Outcasts-Muse-Memory -- python3 ...` を実行すると、
  `Wsl/ERROR_PATH_NOT_FOUND` で exit 127。
- **真因**: 推定。Git Bash（MSYS）は Windows のプログラムに渡す引数のうち `/` で始まるものを Windows の道に書き換える。
  `/mnt/d/...` が書き換えられて、WSL の中に無い道になった。書き換え後の文字列は確かめていない。
- **処方**: 同じコマンドを PowerShell から実行すると動いた。WSL を呼ぶときは PowerShell を使っている。
- **一般化**: Git Bash から Windows のプログラム（wsl・docker など）に Unix 形式の道を渡さない。PowerShell から呼ぶか、
  道を書き換えない手段を確かめてから使う。

## #5 検査器が例外で落ちたときの終了コードが「署名してよい」と同じ 1 だった（2026-12-15）

- **症状**: `subject: 5` の claim が `append.py` を exit 0 で通った（G5）。その後、文字列の subject の claim と並ぶと `check.py` が
  `sorted()` で `TypeError`、`owner: ["x"]` は dict のキーにできず即座に `TypeError` で落ちた。どちらもトレースバックと exit 1。
- **真因**: Python は捕まえていない例外で exit 1 を返す。`check.py` の契約では 1 は「内容の問題。署名してよい」で、cron は数字で分岐する。
  検査が死んだことと、検査が問題を見つけたことが同じ数字になっていた。Neo が 129b5db の上で WSL で再現し、ミュゼが VM で再現した。
- **処方**: ミュゼが 943c8a3 で 2 点を直した。入口で鍵の欄が文字列でなければ exit 1 で拒否 / `check.py` の `main()` を囲んで、例外なら
  stderr に `CHECKER_CRASH` を出して exit 2（台帳が読めないと同じ、署名しない）。test_check 28/28・test_append 24/24。
- **一般化**: 終了コードで分岐させる契約には、**正常に問題を見つけた場合だけでなく、検査そのものが落ちた場合の数字も**書く。
  言語の既定（Python の 1）が契約のどれかの意味と重なっていないかを確かめる。落ちたときは「安全な側」（署名しない・止める）に倒れる数字にする。
  検査の結果を読む側（ground.py のような報告）も、stdout の文言ではなく終了コードを見る — 見ていないと報告が死を「問題 0」と書く（G7、未解消）。
