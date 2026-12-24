[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | **日本語**

# mstack

日々のエンジニアリング業務で使っている Agent Skills 集です。曖昧なアイデアの整理から実装可能な `spec.md` の作成、実装、レビュー、実環境での受け入れ検証までを一貫して扱えます。Claude Code、Codex、Cursor など [Agent Skills](https://agentskills.io) 対応ツールで利用できます。

コーディングエージェントはコードを書くのが速い一方で、誤った方向に進んだり、検証を省いたり、別の箇所を壊したりするのも同じくらい速いです。**mstack** は、重いフレームワークに縛られずにこうした失敗を防ぐための、小さく組み合わせ可能な 16 個のスキル集です。

フォークして自分の開発フローに合わせて自由に調整してください。

## はじめに

普段覚える必要があるのは **3 つの入口スキル** だけです。必要に応じて他のスキルを自動で呼び出しますし、個別のスキルを直接指名したり普段の言葉で呼び出したりすることもできます。

```text
think  ──▶  spec  ──▶  build
(方向決定)  (仕様作成)  (実装・レビュー・検証)
```

- 方針がまだ固まっていない・作る価値があるか迷っているとき: **`think`** で現状を調べ、意思決定できる提案を出します。
- 方向が決まり、要件とタスクを整理したいとき: **`spec`** で目的・機能マップ・要件と受け入れ基準・決定事項・設計・タスク表を 1 つの `spec.md` にまとめます。
- `spec.md` が確定し、実装に進むとき: **`build`** でタスク表を順に実装・テスト・機能マップ更新し、`review` と `verify` につなぎます。

```text
/mstack:think 注文一覧が 7〜8 秒かかります。Redis キャッシュを入れるべきか、まず原因を直す方がよいか検討して。
/mstack:spec 注文一覧にメモ機能を追加する spec を書いて、実装タスクに分解して。
/mstack:build docs/changes/2026-12-24-order-note/spec.md の T-001 から T-003 を実装して。
```

## インストール

同じスキルが重複しないよう、各クライアントにつき 1 つの方法だけを選んでください。

<details open>
<summary><strong>Claude Code</strong></summary>

ワンステップインストール（Claude Code 2.1.275 以降）:

```bash
/plugin install mstack --marketplace xiaoming728/mstack
```

またはマーケットプレイスを追加してからインストール:

```bash
/plugin marketplace add xiaoming728/mstack
/plugin install mstack@xiaoming728-mstack
```

サードパーティのマーケットプレイスは既定で自動更新が無効です。手動更新コマンド:

```bash
claude plugin update mstack@xiaoming728-mstack
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add xiaoming728/mstack
codex plugin add mstack@xiaoming728-mstack
```

マーケットプレイスの更新:

```bash
codex plugin marketplace upgrade xiaoming728-mstack
```

</details>

<details>
<summary><strong>その他のエージェント（<code>npx skills</code>）</strong></summary>

```bash
npx skills@latest add xiaoming728/mstack
```

更新の確認と適用:

```bash
npx skills@latest check
npx skills@latest update
```

</details>

<details>
<summary><strong>手動コピー（ローカル編集向け）</strong></summary>

```bash
git clone https://github.com/xiaoming728/mstack.git
cp -R mstack/skills/* ~/.claude/skills/   # Claude Code
cp -R mstack/skills/* ~/.codex/skills/    # Codex
cp -R mstack/skills/* ~/.agents/skills/   # 共有スキルディレクトリ
```

</details>

## mstack を作った理由

実務でコーディングエージェントを使うと、失敗の多くは次の 3 パターンに集約されます。

1. **曖昧なまま書き始める**。短い指示だけで仕様を推測して 600 行書いたあとに認識違いに気づきます。`think`・`grill`・`reframe`・`define`・`demo`・`spec` で実装前に前提を固めます。
2. **場当たり修正で別機能を壊す**。再現せず推測で直したり、呼び出し元や共有データを追わずに変更したりしてリグレッションを生みます。`design`・`tdd`・`debug`・`impact` で再現・境界設計・影響範囲の確認を徹底します。
3. **動かさずに「完了」と言う**。モックだけのテスト通過は動作保証になりません。`review`・`verify`・`map` で実装と読み取り専用の受け入れ検証を分離し、継続メンテされる機能マップに沿って実アプリで確認します。

## スキル一覧（16 個）

### 要件整理・仕様策定（8 個）

| スキル | 呼びかけ例 | 役割 |
| --- | --- | --- |
| [think](skills/think/SKILL.md) | 「方針を考えて」「X を作る価値はある？」 | **入口**。コードと現状を調べ、意思決定できる提案を 1 つ出します。 |
| [grill](skills/grill/SKILL.md) | 「要件を詰めて」「質問して整理して」 | 理解を言い換えたうえで、推奨案付きで段階的に質問し決定表を作ります。 |
| [reframe](skills/reframe/SKILL.md) | 「これ専門用語で何と言う？」「要件を具体化して」 | 曖昧な違和感に対応する定石や用語を見つけ、伝わる要件に書き直します。 |
| [research](skills/research/SKILL.md) | 「X を調査して」「なぜこの実装になった？」 | 一次情報（コード・Git 履歴・公式ドキュメント）を調べ、出典付き 1 ページにまとめます。 |
| [define](skills/define/SKILL.md) | 「指標の定義を揃えて」「注文状態を整理して」 | 業務用語・集計定義・ルール・状態遷移をプロジェクト用語集に確定します。 |
| [demo](skills/demo/SKILL.md) | 「UI 案を 3 つ作って」「動くデモを作って」 | UI 比較・状態遷移検証・開発引き継ぎ用の動くプロトタイプを作ります。 |
| [spec](skills/spec/SKILL.md) | 「spec を書いて」「タスクに分解して」 | **入口**。実装可能な `spec.md` を 1 ファイルで作成します（検証スクリプト付き）。 |
| [unslop](skills/unslop/SKILL.md) | 「AI っぽい表現を直して」「自然な文章にして」 | ドキュメントや連絡文から定型的な AI 表現を除きます（中国語チェッカー付き）。 |

### 実装・レビュー・検証（8 個）

| スキル | 呼びかけ例 | 役割 |
| --- | --- | --- |
| [build](skills/build/SKILL.md) | 「spec に沿って実装して」「T-002 をやって」 | **入口**。`spec.md` のタスク表を順に実装・テスト・進捗/マップ更新し、レビューと検証に渡します。 |
| [design](skills/design/SKILL.md) | 「先にインターフェースを決めて」「構成を比較して」 | 実装前にモジュール境界・I/F・データ構造を定義し、重要変更は 2 案以上比較します。 |
| [tdd](skills/tdd/SKILL.md) | 「TDD で進めて」「先に失敗テストを書いて」 | 要件から失敗する振る舞いテストを先に書き、最小限の実装で通すサイクルを回します。 |
| [debug](skills/debug/SKILL.md) | 「このエラーを調べて」「遅い原因を探して」 | 安定再現コマンドを作って証拠から根本原因を特定し、修正と回帰テストを入れます。 |
| [impact](skills/impact/SKILL.md) | 「これを変えるとどこに影響する？」 | grep で追えない共有データ・暗黙契約・タイミング問題を調べ、実行して裏付けます。 |
| [review](skills/review/SKILL.md) | 「このブランチをレビューして」 | 要件・境界条件・規約に対する読み取り専用レビュー。裏付けのある指摘だけ最大 2 周で扱います。 |
| [verify](skills/verify/SKILL.md) | 「本当にできているか受け入れ確認して」 | 実稼働アプリで要件を 1 つずつ読み取り専用検証し、合格・不合格・要追試を証拠付きで返します。 |
| [map](skills/map/SKILL.md) | 「機能マップを作って」「マップを更新して」 | ユーザー視点の機能マップ（`features/*.md`）と起動・操作・後片付け手順を作成・保守します。 |

### スキル同士の連携

- **`think`** は不足に応じて `reframe`・`research`・`grill`・`define`・`demo` を呼び、方針決定後に `spec` へ渡します。
- **`spec`** は `grill`・`define`・`demo`・`unslop` と `map` の機能マップを参照し、確定後に `build` へ渡します。
- **`build`** は必要に応じて `design`・`tdd`・`debug`・`impact` を呼び、マップを更新したうえで `review` → `verify` で締めます。

## 自分向けにカスタマイズする

利用モデル・デフォルトブランチ・リリース規約・社内ルールなどの個人設定はスキル本体ではなく自分の `CLAUDE.md` や `AGENTS.md` に書いてください。本体を更新しても設定が上書きされません。

> 注記: 各スキルの `SKILL.md` 本文は中国語で書かれていますが、ディレクトリ構成とマニフェストは標準の Agent Skills 仕様に準拠しています。

## 動作要件

- **Python 3.9+** (`spec` と `unslop` 同梱のチェックスクリプト用)
- **Node.js 22+** (外部依存なし、ローカル検証 `npm run verify` 用)

## ローカル検証

```bash
npm run verify     # 構成チェック + 全回帰テスト
npm run check      # マニフェスト・frontmatter・相対リンクの検証のみ
npm test           # 回帰テストのみ
```

Claude Code が入っている環境では `claude plugin validate .` でもプラグインマニフェストを検証できます。

## 参考元

各スキルはオリジナルを読んだうえで 1 つのワークフローに再構成しています。一覧は英語版 [README.md](README.md#credits--references) を参照してください。
