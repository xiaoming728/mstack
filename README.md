**English** | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

# mstack

**Website: [mstack.xiaoming728.com](https://mstack.xiaoming728.com)**

The agent skills I use every day for real engineering work, from sorting out a fuzzy idea to verifying the shipped code. Compatible with Claude Code, Codex, Cursor, and any agent that supports [Agent Skills](https://agentskills.io).

Agents are fast at writing code and just as fast at building the wrong thing, skipping verification, or breaking a feature two files away. **mstack** is a small, composable set of 23 skills built to stop those failure modes without locking you into a heavy framework.

Fork it, edit it, and make it yours.

## Get Started

You only need to remember **three entry skills**. Each one calls the others when needed, or you can invoke the others directly in plain language. `ship`, `arena`, `swarm`, and `retro` have bigger side effects or costs, so they only start when you type the command. Commands below are for Claude Code; in Codex, type `$` and pick the skill:

![mstack workflow: think, spec, build, ship, and when each of the 23 skills is used](docs/workflow.svg)

- Start with **`think`** when the direction is still unclear and you want a concrete recommendation before writing anything.
- Start with **`spec`** when you know what you want and need one `spec.md` covering requirements, feature map, decisions, design, and tasks.
- Start with **`build`** when `spec.md` is finalized and you want task-by-task implementation, tests, code review, and real-path verification.
- Type **`/mstack:ship`** when the work is verified: it merges into the integration branch, writes a release checklist, opens the PR, and stops there for you to merge.

```text
/mstack:think Should we add Redis caching to the order list, or fix the slow query directly?
/mstack:spec Add order remarks to the order list and break it into implementable tasks.
/mstack:build Implement T-001 through T-003 from docs/changes/2026-12-24-order-note/spec.md.
```

## Installation

Pick one method per client so you do not end up with duplicate skills.

<details open>
<summary><strong>Claude Code</strong></summary>

One-step install (Claude Code 2.1.275+):

```bash
/plugin install mstack --marketplace xiaoming728/mstack
```

Or add the marketplace first, then install:

```bash
/plugin marketplace add xiaoming728/mstack
/plugin install mstack@xiaoming728-mstack
```

Third-party marketplaces leave auto-update off by default. Update manually with:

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

Update to the latest version:

```bash
codex plugin marketplace upgrade xiaoming728-mstack
```

</details>

<details>
<summary><strong>Any Other Agent (<code>npx skills</code>)</strong></summary>

```bash
npx skills@latest add xiaoming728/mstack
```

Check and update manually:

```bash
npx skills@latest check
npx skills@latest update
```

</details>

<details>
<summary><strong>Manual Copy (Editable Local Files)</strong></summary>

```bash
git clone https://github.com/xiaoming728/mstack.git
```

Then run the line for your client:

```bash
mkdir -p ~/.claude/skills && cp -R mstack/skills/* ~/.claude/skills/   # Claude Code
mkdir -p ~/.codex/skills && cp -R mstack/skills/* ~/.codex/skills/     # Codex
mkdir -p ~/.agents/skills && cp -R mstack/skills/* ~/.agents/skills/   # Shared agents directory
```

</details>

## Why mstack

Most coding-agent failures fall into three buckets:

1. **Building the wrong thing.** You give a short prompt, the agent guesses five business rules, and you only find out after reading 600 lines of diff. `think`, `grill`, `reframe`, `define`, `demo`, and `spec` settle ambiguity before code is written.
2. **Patching symptoms and breaking neighbors.** Fixing one line without tracing callers or reproducing the root cause turns small changes into regressions. `design`, `tdd`, `debug`, and `impact` force reproduction, clear boundaries, and blast-radius checks.
3. **Calling it "done" without running it.** Passing a mock test is not proof that the feature works. `review`, `verify`, and `map` separate authoring from read-only verification against a long-lived feature map.

## Skills (23)

### Shaping & Spec (8)

| Skill | Say | What it does |
| --- | --- | --- |
| [think](skills/think/SKILL.md) | "how should we approach X" / "is X worth building" | **Entry.** Inspects the codebase and gives one concrete recommendation you can approve or reject. |
| [grill](skills/grill/SKILL.md) | "grill me on X" / "ask me until it's clear" | Restates your goal, interviews you in rounds with recommended options, and outputs a decision table. |
| [reframe](skills/reframe/SKILL.md) | "I don't know what this is called" / "sharpen this" | Finds the established concept or terminology behind a vague feeling and rewrites the ask clearly. |
| [research](skills/research/SKILL.md) | "research X" / "why was Y built this way" | Investigates primary sources (code, git history, official docs) and writes a one-page cited brief. |
| [define](skills/define/SKILL.md) | "define metric X" / "clarify order states" | Locks down domain terms, formulas, business rules, and state transitions in a project glossary. |
| [demo](skills/demo/SKILL.md) | "mock up 3 UI options" / "build a clickable demo" | Builds throwaway or handoff prototypes to compare UI, test state flows, or align before coding. |
| [spec](skills/spec/SKILL.md) | "write a spec for X" / "break X into tasks" | **Entry.** Writes one actionable `spec.md` (goals, feature map, requirements, decisions, design, tasks) with a validation script. |
| [unslop](skills/unslop/SKILL.md) | "remove AI tone" / "make this sound human" | Strips AI filler and corporate phrasing from docs and messages; includes a Chinese slop checker script. |

### Building, Verification & Release (9)

| Skill | Say | What it does |
| --- | --- | --- |
| [build](skills/build/SKILL.md) | "start building from spec" / "do T-002" | **Entry.** Executes the `spec.md` task table in order, runs tests, updates progress, and hands off to review and verification. |
| [design](skills/design/SKILL.md) | "design the interface first" / "compare architectures" | Defines module boundaries, interfaces, and data structures before coding; compares at least two distinct designs for non-trivial changes. |
| [tdd](skills/tdd/SKILL.md) | "use TDD" / "write a failing test first" | Writes a failing behavior test from requirements first, then minimal code to pass, one behavior at a time. |
| [debug](skills/debug/SKILL.md) | "debug this error" / "find why X is slow" | Builds a reliable reproduction command first, narrows down the root cause with evidence, then fixes and locks it with a regression test. |
| [impact](skills/impact/SKILL.md) | "what will changing X break" / "is this safe" | Traces hidden callers, shared data, and timing risks beyond grep, proving key claims by running code. |
| [review](skills/review/SKILL.md) | "review this branch" / "check the last commit" | Read-only review against requirements, edge cases, and standards; keeps only proven findings, capped at two rounds. |
| [verify](skills/verify/SKILL.md) | "verify this is really done" | Read-only acceptance check against each requirement on the real running app; outputs Pass, Fail, or Pending with evidence. |
| [map](skills/map/SKILL.md) | "build a feature map" / "update the map" | Creates and maintains user-facing feature maps (`features/*.md`) plus runnable start, drive, and cleanup steps used by `spec` and `verify`. |
| [ship](skills/ship/SKILL.md) | Type `/mstack:ship` | Merges verified work into the integration branch, writes a release checklist, and opens the PR. Never merges the release branch or deploys. |

### Explaining (1)

| Skill | Say | What it does |
| --- | --- | --- |
| [show](skills/show/SKILL.md) | "draw this out for me" / "make a page my team can read" | Explains code, flows, changes, or data with a picture: a small sketch in chat, or a single HTML page you can share. Each point is made once; a script checks the page for overlapping lines, clipped text, and excess length. |

### Parallel Work, Retros & Browser (5)

| Skill | Say | What it does |
| --- | --- | --- |
| [arena](skills/arena/SKILL.md) | Type `/mstack:arena` plus the problem | Several candidates solve the same problem independently; a blind review picks a base, then the best parts of the others are worked in. |
| [swarm](skills/swarm/SKILL.md) | Type `/mstack:swarm` plus the task | Splits work into non-overlapping slices, runs them at once, then checks coverage, removes duplicates, and reports with evidence. |
| [guard](skills/guard/SKILL.md) | "you made that mistake again" / "add a guardrail" | Turns a repeated mistake into an automatic check, and proves on the real mistake that the check catches it. |
| [retro](skills/retro/SKILL.md) | Type `/mstack:retro`, optionally with "trim my CLAUDE.md" or "which skills did I use in the last 3 days" | Records lessons where they belong, removes useless or duplicate rules, and counts skill use across sessions, keeping loaded, used, and verified apart. Lists changes first and edits only after you agree. |
| [browse](skills/browse/SKILL.md) | "look at the page I have open" / "click through this site" | Controls Chrome and checks each step. Highlights the target and shows the AI's next action beside the cursor. Remembers site notes and runs saved flows. For your own app, it runs existing tests first and checks what they miss. Includes the local browser controller. Requires Chrome and [uv](https://docs.astral.sh/uv/getting-started/installation/). |

### How Skills Compose

See the [workflow diagram](#get-started) above for the full picture.

- **`think`** calls `reframe`, `research`, `grill`, `define`, and `demo` based on what is missing, then hands off to `spec`.
- **`spec`** calls `grill`, `define`, `demo`, `unslop`, and references the feature map maintained by `map`, then hands off to `build`.
- **`build`** calls `design`, `tdd`, and `debug` as needed, checks shared changes with `impact`, and hands off to `review` and `verify`. Once tests pass on a dedicated development branch or in a dedicated worktree, `map` can create or update the affected entries on the current branch without asking. On other branches, `build` asks first. When you want to release, it prompts you to type `/mstack:ship`.
- **`verify`** uses `browse` for web checks. For local pages, `demo`, `show`, `debug`, and `map` also use its isolated Chrome mode.
- **`show`** runs the text in its diagrams and pages through `unslop` before delivery.
- **`retro`** passes rules that can be checked automatically to `guard`, once you agree.

If a referenced skill is not installed, the calling skill carries out that step directly instead of failing.

## What Gets Created in Your Repo

Files are created on demand when you run the matching skill. If your repository already has its own docs, glossary, or verification map (such as `.agents/skills/verify-*/`), mstack reuses your existing layout.

```text
your-project/
├── GLOSSARY.md                                   # define: domain terms, metric formulas, rules, and state transitions
├── docs/
│   ├── changes/
│   │   └── 2026-12-24-order-note/
│   │       ├── spec.md                           # spec / build: goals, requirements, decisions, design, and task progress
│   │       ├── release-checklist.md              # ship: release scope, DB/config changes, rollout order, rollback
│   │       └── demo/                             # demo: clickable prototypes (kept separate from production code)
│   │           └── index.html
│   ├── research/
│   │   └── 2026-12-24-paynow-reconciliation/     # research: one folder per topic (skipped if you only asked for a chat reply)
│   │       └── paynow-reconciliation.md          #   one-page cited brief (plus any supporting notes or scripts)
│   ├── adr/
│   │   └── 0001-order-timeout-45m.md             # define: hard-to-reverse decisions (created only when warranted)
│   └── map/                                      # map / spec / build: long-lived verification guide and feature map
│       ├── README.md                             #   start, health-check, drive, evidence, and cleanup commands
│       └── features/
│           ├── README.md                         #   feature index and cross-feature known issues
│           └── order-list.md                     #   sub-features, user POV entry, driving steps, and gotchas
└── src/ & tests/                                 # build / tdd / debug: application code and tests tagged with R-001 IDs
```

Skills that focus on thinking, analysis, or read-only checks (`think`, `grill`, `reframe`, `design`, `impact`, `review`, `verify`, `unslop`) reply directly or update `spec.md` without scattering extra files in your repo.

## Make Them Yours

Keep personal preferences (your model lineup, default branches, deployment guardrails, or company conventions) in your own `CLAUDE.md` or `AGENTS.md`, not inside these skill files. That way you can pull updates cleanly without losing your setup.

> Note: the skill prompts themselves are written in Chinese (tailored for Chinese-language workflows), while the directory structure and manifests follow the standard Agent Skills specification.

## Requirements

- **Python 3.9+** for the bundled validation scripts in `spec` and `unslop`.
- **Chrome and [uv](https://docs.astral.sh/uv/getting-started/installation/)** for `browse`. uv sets up Python 3.11+ and the dependencies pinned in `browse.py.lock`. The first run may need internet access. No global browser command or separate helper installation is needed.
- **Node.js 22+** for repository checks. `npm run verify` also uses Python and uv for regression tests.

## Repository Layout

```text
mstack/
├── skills/                        # Single source of truth: skills/<name>/SKILL.md
├── plugin.json                    # Plugin manifest (agent-plugins.org 1.0.0)
├── .claude-plugin/
│   ├── plugin.json                # Claude Code plugin manifest (must match root plugin.json)
│   └── marketplace.json           # Claude Code plugin marketplace manifest
├── CHANGELOG.md                   # What changed in each version
├── CONTRIBUTING.md                # Issue, PR, and release conventions
├── .github/                       # CI, release workflow, issue and PR templates
├── scripts/check.mjs              # Zero-dependency structure and link validator
├── scripts/workflow-svg.mjs       # Generates the workflow diagram in docs/ (three languages)
├── tests/                         # Regression tests for structure and skill scripts
└── package.json                   # Scripts only, zero runtime dependencies
```

## Local Validation

```bash
npm run verify     # Structure check + all regression tests
npm run check      # Manifest, frontmatter, and relative link checks
npm test           # Regression tests only
```

If you have Claude Code installed, you can also validate the plugin manifests with:

```bash
claude plugin validate .
```

To add a new skill, create `skills/<name>/SKILL.md` with valid `name` (matching the directory) and `description` (<= 1024 chars) frontmatter, then run `npm run verify`. See [CONTRIBUTING.md](CONTRIBUTING.md) for issue, PR, and release conventions, and [CHANGELOG.md](CHANGELOG.md) for version history (both in Chinese).

## Credits & References

The skills draw on the projects below. `browse` also ships a local browser controller adapted from Browser Use's [browser-harness 0.1.16](https://github.com/browser-use/browser-harness/tree/7080b112d508459236a4124d874637f980b44ba3/src/browser_harness). The source notes (`UPSTREAM.md`) and original MIT license (`LICENSE`) are in `skills/browse/scripts/browser_harness/`.

| Skill | Sources and inspiration |
| --- | --- |
| think | [Waza](https://github.com/tw93/Waza) `think`, [superpowers](https://github.com/obra/superpowers) `brainstorming` |
| grill | [mattpocock/skills](https://github.com/mattpocock/skills) `grilling`, `to-questionnaire`, pstack `in-your-own-words` |
| reframe | pstack `reframe`, `sharpen` |
| research | mattpocock/skills `research`, pstack `how`, `why`, Waza `learn` |
| define | mattpocock/skills `domain-modeling` |
| demo | mattpocock/skills `prototype`, [anthropics/skills](https://github.com/anthropics/skills) `frontend-design` (Apache-2.0) |
| spec | mattpocock/skills `to-spec`, `to-tickets`, `grilling`, pstack `architect`, `figure-it-out`, `create-verification-skill` |
| unslop | pstack `unslop`, Waza `write` |
| build | mattpocock/skills `implement` |
| design | pstack `architect`, mattpocock/skills `codebase-design` |
| tdd | mattpocock/skills `tdd`, pstack `tdd` |
| debug | mattpocock/skills `diagnosing-bugs` |
| impact | pstack `blast-radius` |
| review | mattpocock/skills `code-review`, pstack `interrogate` |
| verify | Author's own `verify` workflow |
| map | pstack `create-verification-skill`, `maintain-verification-skill` |
| show | `show-me` |
| ship | mattpocock/skills `pr`, [tstack](https://github.com/t3dotgg/tstack) `full-stop`, `file-pr` |
| arena | pstack `arena` |
| swarm | pstack `swarm` |
| guard | pstack `correct`, [Harness²](https://github.com/google-research/harness2) |
| retro | mattpocock/skills `retro`, pstack `reflect`, `no-prose`, [Harness²](https://github.com/google-research/harness2) |
| browse | Local controller and skill from browser-harness, [cursor-team-kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) `control-ui` |

`pstack` lives in [cursor/plugins](https://github.com/cursor/plugins). Referenced upstream projects are MIT-licensed unless noted otherwise.

## Friendly Links

- [LINUX DO](https://linux.do): a Chinese-language community for developers and tech enthusiasts

## License

[MIT](LICENSE)
