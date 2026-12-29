[English](README.md) | [简体中文](README.zh-CN.md) | **繁體中文**

# mstack

**官網：[mstack.xiaoming728.com](https://mstack.xiaoming728.com/zh-tw)**

我日常開發使用的 agent skills 集合：從釐清模糊想法、撰寫可直接開發的 spec，到實作、審查與真實路徑驗收。相容 Claude Code、Codex、Cursor 及支援 [Agent Skills](https://agentskills.io) 規範的工具。

AI 寫程式很快，但也同樣很快會做錯方向、跳過驗證，或改壞其他檔案的既有功能。**mstack** 是一組小巧可組合的 23 個技能，重點在於先想清楚、寫對並確實驗證，而不把你鎖死在厚重框架裡。

歡迎 fork 並改造成符合你工作流程的版本。

## 快速開始

平時只需記住**三個入口技能**。它們會依需求呼叫其他技能，其餘技能也可以單獨點名或直接用自然語言觸發；`ship`、`arena`、`swarm`、`retro` 影響範圍或花費較大，只能由你輸入指令啟動。下面的指令以 Claude Code 為例，Codex 裡輸入 `$` 再選技能：

![mstack 工作流：think、spec、build、ship，以及 23 個技能各在什麼時候用](docs/workflow.zh-TW.svg)

- 想法還沒定案、不確定值不值得做：用 **`think`**，先查清現況，給出一份能拍板的方案。
- 方向已定、需要對齊需求與任務：用 **`spec`**，產出一份包含目標、功能地圖、需求與驗收、決策、技術設計與任務表的 `spec.md`。
- `spec.md` 已定稿、準備動工：用 **`build`**，逐項開發、跑測試，再交給 `review` 與 `verify`。
- 驗收過了、準備發版：輸入 **`/mstack:ship`**，合入整合分支、寫發版清單、提 PR，停在等你合併那一步。

```text
/mstack:think 訂單列表開啟要七八秒，該加 Redis 快取還是直接查根因優化？
/mstack:spec 幫訂單列表加上備註欄位，寫清楚需求並拆成可執行的任務。
/mstack:build 依照 docs/changes/2026-12-24-order-note/spec.md 完成 T-001 到 T-003。
```

## 安裝

每個用戶端只選一種方式，避免安裝到兩份同名技能。

<details open>
<summary><strong>Claude Code</strong></summary>

一步安裝（Claude Code 2.1.275 以上）：

```bash
/plugin install mstack --marketplace xiaoming728/mstack
```

或先加入市場再安裝：

```bash
/plugin marketplace add xiaoming728/mstack
/plugin install mstack@xiaoming728-mstack
```

第三方插件市場預設不自動更新，手動更新指令：

```bash
claude plugin marketplace update xiaoming728-mstack
claude plugin update mstack@xiaoming728-mstack
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add xiaoming728/mstack
codex plugin add mstack@xiaoming728-mstack
```

更新到最新版：

```bash
codex plugin marketplace upgrade xiaoming728-mstack
```

</details>

<details>
<summary><strong>其他用戶端（<code>npx skills</code>）</strong></summary>

```bash
npx skills@latest add xiaoming728/mstack
```

手動檢查與更新：

```bash
npx skills@latest check
npx skills@latest update
```

</details>

<details>
<summary><strong>手動複製（方便本機自行修改）</strong></summary>

```bash
git clone https://github.com/xiaoming728/mstack.git
```

再依你的用戶端選一行執行：

```bash
mkdir -p ~/.claude/skills && cp -R mstack/skills/* ~/.claude/skills/   # Claude Code
mkdir -p ~/.codex/skills && cp -R mstack/skills/* ~/.codex/skills/     # Codex
mkdir -p ~/.agents/skills && cp -R mstack/skills/* ~/.agents/skills/   # 共用技能目錄
```

</details>

## 為什麼做 mstack

使用 coding agent 開發實際專案時，最常見的三種失誤：

1. **還沒想清楚就開寫**。一句簡短需求交出去，agent 自行猜了五條業務規則，寫完 600 行 diff 才發現方向全錯。`think`、`grill`、`reframe`、`define`、`demo`、`spec` 在動手寫碼前把歧義先收斂。
2. **只補表面、改一處壞一片**。不先重現就猜根因、不追蹤呼叫端就動共用資料，小修改也容易造成回歸。`design`、`tdd`、`debug`、`impact` 強制先重現、定邊界並查影響範圍。
3. **自稱已完成卻沒實際跑過**。靠 mock 過測試不等於功能真的能用。`review`、`verify`、`map` 將開發與唯讀驗收分離，對照長期維護的功能地圖在真實程式裡逐條驗證。

## 技能清單（23 個）

### 釐清需求（8 個）

| 技能 | 平常怎麼說 | 做什麼 |
| --- | --- | --- |
| [think](skills/think/SKILL.md) | 「幫我出個方案」 / 「有沒有必要做 X」 | **入口**。先查現況與缺口，給出一份能拍板的建議。 |
| [grill](skills/grill/SKILL.md) | 「追問我」 / 「把需求問清楚」 | 先複述理解，再分輪追問關鍵決策並附推薦，產出決策表。 |
| [reframe](skills/reframe/SKILL.md) | 「這在業內叫什麼」 / 「幫我把需求寫具體」 | 把模糊感受對應到成熟概念與術語，改寫成清楚需求。 |
| [research](skills/research/SKILL.md) | 「調研一下 X」 / 「當初為什麼這樣做」 | 查一手來源（程式碼、提交紀錄、官方文件），寫一頁附出處的結論。 |
| [define](skills/define/SKILL.md) | 「統一口徑」 / 「整理訂單狀態」 | 定義業務名詞、數值口徑、規則與狀態流轉，寫入專案詞彙表。 |
| [demo](skills/demo/SKILL.md) | 「做幾版原型看看」 / 「做個能點的 demo」 | 製作可點擊測試的原型，用來比較介面、驗證流程或交接給開發。 |
| [spec](skills/spec/SKILL.md) | 「寫一份 spec」 / 「拆成任務給開發」 | **入口**。把需求寫成一份可直接開發的 `spec.md`，內建核對腳本。 |
| [unslop](skills/unslop/SKILL.md) | 「去掉 AI 味」 / 「改得像人寫的」 | 移除文件與訊息裡的 AI 套話與官腔，內建中文檢查腳本。 |

### 開發到發版（9 個）

| 技能 | 平常怎麼說 | 做什麼 |
| --- | --- | --- |
| [build](skills/build/SKILL.md) | 「照 spec 開始開發」 / 「做 T-002」 | **入口**。按 `spec.md` 任務表逐項開發、測試、更新進度，交審查與驗收。 |
| [design](skills/design/SKILL.md) | 「先定介面與資料結構」 / 「比較兩種架構」 | 寫碼前定下模組邊界、介面與資料結構，非小改至少比較兩種結構。 |
| [tdd](skills/tdd/SKILL.md) | 「用 TDD 做」 / 「先寫測試再改」 | 先寫會失敗的行為測試，再寫剛好通過的程式碼，一次處理一個行為。 |
| [debug](skills/debug/SKILL.md) | 「查一下報錯」 / 「為什麼變慢了」 | 先建立可穩定重現的指令，用證據找根因，修復後補回歸測試。 |
| [impact](skills/impact/SKILL.md) | 「改這個會影響哪裡」 / 「這樣改安全嗎」 | 追查 grep 找不到的隱藏呼叫端、共用資料與併發風險，關鍵判斷跑程式證明。 |
| [review](skills/review/SKILL.md) | 「review 這個分支」 / 「看最近一次提交」 | 對照需求、邊界與規範進行唯讀審查，只留有證據的問題，最多兩輪。 |
| [verify](skills/verify/SKILL.md) | 「幫我驗收」 / 「確認真的做好了嗎」 | 對照需求在真實執行的程式裡逐條驗收，只查不改，輸出通過、不通過或待補驗。 |
| [map](skills/map/SKILL.md) | 「建立功能地圖」 / 「功能地圖過時了」 | 建立與維護使用者視角的功能地圖（`features/*.md`）及啟動、操作與清理步驟，供 `spec` 與 `verify` 使用。 |
| [ship](skills/ship/SKILL.md) | 輸入 `/mstack:ship` | 把驗收過的改動合入整合分支、寫發版清單、提 PR。不合併發版分支，也不部署。 |

### 講清楚（1 個）

| 技能 | 平常怎麼說 | 做什麼 |
| --- | --- | --- |
| [show](skills/show/SKILL.md) | 「畫出來給我看」 / 「做張圖給同事看」 | 把程式碼、流程、改動或資料畫出來：簡單的畫在回覆裡，複雜的做成一頁能轉發的 HTML。話只說一遍，內建檢查腳本，檢查線壓到字、文字裁切與篇幅過長。 |

### 並行、回顧與瀏覽器（5 個）

| 技能 | 平常怎麼說 | 做什麼 |
| --- | --- | --- |
| [arena](skills/arena/SKILL.md) | 輸入 `/mstack:arena` 加題目 | 同一個問題讓幾個候選各做一份，匿名評審後選一份底稿，再把其他幾份的優點融進來。 |
| [swarm](skills/swarm/SKILL.md) | 輸入 `/mstack:swarm` 加任務 | 把工作拆成互不重疊的幾路同時做，最後核對有沒有漏、去掉重複，彙整成一份帶證據的報告。 |
| [guard](skills/guard/SKILL.md) | 「上次說過又犯了」 / 「加一道防線」 | 把反覆犯的錯做成自動檢查，寫錯就報錯，並用真實錯例證明攔得住。 |
| [retro](skills/retro/SKILL.md) | 輸入 `/mstack:retro`，可加「幫 CLAUDE.md 瘦身」或「最近 3 天用了哪些技能」 | 把踩過的坑記到對的地方，清掉沒用和重複的規則；也能跨會話統計技能，載入、使用和結果分開算。先列給你看，同意後再改。 |
| [browse](skills/browse/SKILL.md) | 「看我瀏覽器裡開著的頁面」 / 「打開網頁點一下」 | 操作 Chrome，逐步確認結果。用光框標出目標，滑鼠旁顯示 AI 下一步要做什麼。能讀取網站筆記、執行已儲存的流程。測自己的網頁時，先跑專案現有的測試，再補測遺漏的部分。內建本機控制核心，需要 Chrome 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。 |

### 呼叫關係

全貌見上面的[工作流程圖](#快速開始)。

- **`think`** 依缺口呼叫 `reframe`、`research`、`grill`、`define`、`demo`，拍板後接 `spec`。
- **`spec`** 依需要呼叫 `grill`、`define`、`demo`、`unslop`，讀取 `map` 維護的功能地圖，定稿後接 `build`。
- **`build`** 實作時按需呼叫 `design`、`tdd`、`debug`，改動共用介面或資料格式時加跑 `impact`，依序交給 `review` 與 `verify`。開發測試通過後，獨立開發分支或獨立 worktree 可直接用 `map` 在目前分支建立或更新這次涉及的功能地圖。其他分支先問你。要發版時提示你輸入 `/mstack:ship`。
- **`verify`** 用 `browse` 驗收網頁。`demo`、`show`、`debug` 和 `map` 需要操作本機頁面時也用它的隔離模式。
- **`show`** 畫完後用 `unslop` 改一遍圖裡和頁面上的文字。
- **`retro`** 發現能自動檢查的規則，經你同意後交給 `guard`。

被提到的技能沒安裝時，主技能會直接依那一步的目標自行完成，不會報錯卡住。

## 會在你的專案裡落地哪些檔案

這些檔案都是按需建立的，用到對應技能才會產生，不會先鋪一堆空目錄。若專案已有自己的文件、詞彙表或功能地圖（例如 `.agents/skills/verify-*/`），會優先沿用現有約定。

```text
your-project/
├── GLOSSARY.md                                   # define：業務術語、指標口徑、規則與狀態流轉
├── docs/
│   ├── changes/
│   │   └── 2026-12-24-order-note/
│   │       ├── spec.md                           # spec / build：目標、需求與驗收、決策、技術設計、任務表與進度
│   │       ├── release-checklist.md              # ship：發布範圍、資料表和設定改動、上線順序、回滾
│   │       └── demo/                             # demo：可點擊原型（目錄或檔名帶 demo，不混入正式程式碼）
│   │           └── index.html
│   ├── research/
│   │   └── 2026-12-24-paynow-reconciliation/     # research：依日期與主題分目錄（僅要口頭回答時不建檔）
│   │       └── paynow-reconciliation.md          #   一頁附出處的調研結論（補充資料、腳本可同放該目錄）
│   ├── adr/
│   │   └── 0001-order-timeout-45m.md             # define：難反悔、有替代方案的關鍵決定（僅必要時建立）
│   └── map/                                      # map / spec / build：長期維護的驗收入口與功能地圖（不另建專案 skill）
│       ├── README.md                             #   啟動、自檢、操作、取證與清理指令
│       └── features/
│           ├── README.md                         #   功能索引與跨功能已知問題
│           └── order-list.md                     #   子功能列表、使用者路徑、操作步驟與 Gotchas
└── src/ & tests/                                 # build / tdd / debug：正式程式碼與附帶 R-001 編號的測試
```

偏思考、分析或唯讀檢查的技能（`think`、`grill`、`reframe`、`design`、`impact`、`review`、`verify`、`unslop`）預設直接回覆或更新 `spec.md`，不會額外在專案裡建立雜檔。

## 客製成你的版本

請把個人偏好（模型選擇、預設分支、發版紅線或團隊專案約定）留在你自己的 `CLAUDE.md` 或 `AGENTS.md`，不要直接改寫技能檔本身，未來拉取更新時才不會遺失設定。

> 說明：各技能的 `SKILL.md` 提示詞正文以簡體中文撰寫，目錄結構與清單完全遵循標準 Agent Skills 規範。

## 環境需求

- **Python 3.9+** 用於執行 `spec` 與 `unslop` 內附的檢查腳本。
- 使用 `browse` 需要 **Chrome 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)**。uv 會自動準備 Python 3.11+ 和 `browse.py.lock` 鎖定的相依套件，首次執行可能需要連網。無須另裝全域瀏覽器指令或助手。
- **Node.js 22+** 用於檢查儲存庫。`npm run verify` 還會用 Python 和 uv 執行回歸測試。

## 本機驗證

```bash
npm run verify     # 結構檢查 + 全部回歸測試
npm run check      # 只檢查清單、frontmatter 與相對連結
npm test           # 只執行回歸測試
```

若本機有安裝 Claude Code，也可執行 `claude plugin validate .` 驗證插件清單。

提 issue、PR 和發版的約定見 [CONTRIBUTING.md](CONTRIBUTING.md)，各版本改了什麼見 [CHANGELOG.md](CHANGELOG.md)（皆為簡體中文）。

## 參考來源

`browse` 內建的本機瀏覽器控制核心改自 Browser Use 的 [browser-harness 0.1.16](https://github.com/browser-use/browser-harness/tree/7080b112d508459236a4124d874637f980b44ba3/src/browser_harness)。`skills/browse/scripts/browser_harness/` 下保留了來源與修改說明（`UPSTREAM.md`）及原始 MIT 授權條款（`LICENSE`）。

各技能的來源與參考專案詳見英文版 [README.md](README.md#credits--references) 與簡體中文版 [README.zh-CN.md](README.zh-CN.md#参考来源)。

## 友情連結

- [LINUX DO](https://linux.do)：中文技術社群

## 授權條款

[MIT](LICENSE)
