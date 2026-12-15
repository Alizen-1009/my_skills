# my_skills

A portable, secret-free personal configuration repository for the [Pi coding agent](https://pi.dev/). It keeps my Pi CLI version, settings, extensions, packages, and curated skills reproducible across development machines, while still supporting skill installation for Codex and Claude Code.

## Purpose

This repository is the source of truth for the parts of my Pi environment that are safe and useful to share between machines:

- install the pinned Pi CLI version;
- restore portable Pi preferences;
- install pinned Pi packages and extension configuration;
- install personal skills and selected upstream skill collections;
- make a new machine usable with one bootstrap command.

It deliberately does **not** synchronize credentials, conversation history, trust decisions, caches, or other machine-specific runtime state.

## What is synchronized

| Resource | Repository source | Installed location |
| --- | --- | --- |
| Pi CLI | `piVersion` in `pi-packages.json` + reviewed runtime compatibility patch | global npm installation |
| Portable Pi settings | `pi-config/settings.patch.json` | merged into `~/.pi/agent/settings.json` |
| Extension configuration | `pi-config/` | matching paths under `~/.pi/agent/` |
| Pi packages | `pi-packages.json` | managed by `pi install` |
| Personal skills | `skills/` | `~/.pi/agent/skills/` by default |
| Upstream skills | `external/` + `skill-sources.json` | `~/.pi/agent/skills/` by default |

Package versions and Git revisions are pinned so two machines do not silently load different extension code.

## What is not synchronized

The following remain local and must never be committed:

- `~/.pi/agent/auth.json` and API keys;
- session history and compaction artifacts;
- `trust.json`, package caches, cloned package contents, and model-catalog caches;
- machine-specific absolute skill paths;
- secrets embedded in MCP or custom-provider configuration.

On a new machine, authenticate separately with `/login`. The default configuration currently uses `openai-codex`, so run `/login openai-codex` when required.

## New machine setup

Prerequisites:

- Git;
- Python `3.9` or newer;
- Node.js `22.19.0` or newer;
- npm available on `PATH`.

```bash
git clone --recurse-submodules https://github.com/Alizen-1009/my_skills.git
cd my_skills
./scripts/bootstrap.sh
```

Bootstrap performs these steps:

1. checks out the recorded submodule revisions;
2. installs or reconciles the pinned Pi CLI version and its reviewed mid-turn compaction guard;
3. installs the selected skills;
4. installs pinned Pi packages;
5. merges portable settings and synchronizes extension configuration.

Then start Pi and authenticate if needed:

```bash
pi
```

```text
/login openai-codex
```

Preview without changing the machine (including leaving submodules untouched):

```bash
./scripts/bootstrap.sh --dry-run
```

## Daily synchronization

Pull repository changes and reconcile the local machine:

```bash
git pull --recurse-submodules
./scripts/bootstrap.sh
```

To change a portable Pi preference, edit `pi-config/settings.patch.json` and run bootstrap. The file uses JSON Merge Patch semantics:

- objects merge recursively;
- arrays and scalar values replace the managed value;
- `null` removes a setting;
- settings not mentioned in the patch remain local.

This preserves Pi's package list, changelog state, and optional machine-specific skill paths while keeping the selected model, thinking level, compaction policy, retry policy, and UI preferences consistent.

## Managed Pi packages

`pi-packages.json` currently pins packages such as:

- `pi-goal-runtime` for persistent, verifiable goals;
- planning, side-question, web access, MCP, subagent, and TUI extensions.

Pi's native compaction stays enabled and owns context-threshold handling and the persisted compaction format. Pi 0.84.2 is patched during bootstrap to check the native threshold after every complete tool batch, compact before the next provider request, and resume the interrupted tool loop. The unattended profile reserves 64K tokens and keeps the most recent 50K tokens; this starts compaction at about 76% on the default 272K model and 50% on enabled 128K models.

The patch is intentionally version-locked: upgrading Pi requires reviewing or removing it rather than silently applying it to unknown code. Goal runs should rely on this native behavior; do not add a separate mid-run compaction extension or pass `--compact-on-oversize` to `/goal`.

After changing package or extension configuration in a running Pi process, run `/reload` or restart Pi. A Pi CLI runtime patch requires a full process restart.

## Skills

Local skills live under `skills/`. Upstream skill repositories are Git submodules under `external/` and are filtered by `skill-sources.json`.

Installation copies skills into the target directory by default, including the contents of linked supporting files. Installed skills are standalone: after installation finishes, you can delete this repository without breaking them. Repository changes do not automatically update installed copies. To replace existing copies intentionally, run `python3 scripts/install-skills.py --agent pi --force` before deleting the repository. Existing symlinks to the current source skills are automatically converted to copies; unrelated destinations are preserved unless `--force` is supplied.

For an explicitly linked development setup only, use `python3 scripts/install-skills.py --agent pi --mode symlink` and keep the repository on disk.

The default set favors specialist workflows over generic always-triggered coding instructions. See [the Astra instruction audit](INSTRUCTION_AUDIT.md) for sources, exclusions, and remaining package-level constraints. An initialized source may remain enabled with every skill explicitly excluded so the installer can prune its old managed links safely.

List the authoritative install set:

```bash
python3 scripts/install-skills.py --list
```

Validate personal skills:

```bash
python3 scripts/validate-skills.py
```

Regenerate and verify the committed catalog after changing local skills or source filters:

```bash
python3 scripts/install-skills.py --write-catalog
python3 scripts/install-skills.py --check-catalog
```

The installer prunes a symlink only when its name is explicitly excluded in `skill-sources.json` and its target exactly matches that excluded source path. Other links, copied directories, and machine-managed skills are left untouched.

Check upstream updates monthly or when a needed fix is available. Update one source at a time, not all submodules blindly. Start with a clean source worktree and preserve any existing local revision changes:

```bash
git -C external/<source> status --short
git -C external/<source> fetch origin
# Replace origin/main if the source uses a different default branch.
git -C external/<source> log --oneline HEAD..origin/main
git -C external/<source> diff HEAD origin/main
# Only after reviewing the selected skills, their resources, and licensing:
git -C external/<source> checkout --detach <reviewed-commit>
```

Inspect new skills against `skill-sources.json`: exclusion-based sources can silently select newly added skills. Review executable resources, permissions, external actions, dependencies, and invocation metadata as well as prose. Keep the previous pin when a migration or licensing decision remains unresolved. Then regenerate/check the catalog, inspect `--dry-run`, and run relevant tests before committing the new submodule revision. A normal bootstrap restores recorded revisions; use it after the reviewed pins are committed, not during an uncommitted upgrade.

Repository pins and installed copies are separate. After review, back up any installed-only edits before using `python3 scripts/install-skills.py --agent pi --force`; it replaces matching destinations. Reload or restart Pi afterward. See [SKILL_TRIGGERS.md](SKILL_TRIGGERS.md) for manual invocation and [UPSTREAM_REVIEW.md](UPSTREAM_REVIEW.md) for the latest update decisions.

### 必须手动触发的技能

以下 8 个技能配置了 `disable-model-invocation: true`，不会参与 Pi 的自动匹配。请显式使用对应命令，后面可以直接附上任务描述。

| 技能 | Pi 命令 | 用途 |
| --- | --- | --- |
| blast-radius | `/skill:blast-radius` | 检查改动的隐性影响和下游风险 |
| grill-with-docs | `/skill:grill-with-docs` | 深挖设计，同时记录术语和架构决策 |
| wayfinder | `/skill:wayfinder` | 为跨会话的大任务建立决策地图 |
| writing-fragments | `/skill:writing-fragments` | 通过访谈收集写作素材，暂不安排结构 |
| writing-beats | `/skill:writing-beats` | 逐个选择和推进文章叙事节点 |
| writing-shape | `/skill:writing-shape` | 将原始素材协作整理成文章 |
| handoff | `/skill:handoff` | 生成供新会话接续的交接文档 |
| teach | `/skill:teach` | 建立持续教学与学习记录工作区 |

例如：`/skill:blast-radius 检查当前 diff 是否会影响其他模块`。

其余技能可按任务自动匹配，也可以显式调用。`grilling` 需要表达深挖意愿，`doc-coauthoring` 的结构化流程需要用户接受，但两者不强制输入命令。完整说明和更新后核对方法见 [SKILL_TRIGGERS.md](SKILL_TRIGGERS.md)。

### AI infrastructure upstream

`external/ai-infra-auto-driven-skills` tracks [BBuf/AI-Infra-Auto-Driven-SKILLS](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS). Its explicit allowlist enables ten skills covering serving benchmarks, capacity planning, profiler analysis, model compute/architecture, SGLang Day-0 support, incident triage, and model PR history. Root-recursive discovery includes both the nested Day-0 skill and the root-level history knowledge base. The installer uses the history directory name `model-pr-optimization-history`; upstream declares its skill name as `model-pr-history-knowledge`.

The video skill remains available in the submodule but is not enabled by default: it requires a substantial toolchain and prescribes self-modification and upstream PR submission. Do not edit upstream copies or perform external submissions without authorization.

**Portability exception:** unlike self-contained skills, this collection contains cross-directory references and commands that assume the upstream repository layout. Keep the complete submodule checkout, resolve references there, and adapt command working directories rather than assuming installed copies contain every referenced resource. GPU/framework environments and optional Python dependencies are provisioned separately; installation does not run upstream scripts. Only replay trusted incident dumps in an isolated, authorized environment, and review model-code trust and server exposure before running benchmarks.

The reviewed revision has no tracked LICENSE file despite plugin metadata referring to one. This submodule registration does not establish redistribution permission; clarify licensing before redistributing its content.

### Humanizer upstream

`external/humanizer` tracks [blader/humanizer](https://github.com/blader/humanizer) as a pinned submodule (MIT, Copyright (c) 2025 Siqi Chen). The root-level `SKILL.md` is installed as `humanizer`, with its license and OpenAI skill metadata retained. Upstream files are kept unchanged; no separate Pi package installation is needed.

Use it to rewrite AI-sounding prose while preserving meaning and matching a supplied writing sample. It checks 26 writing patterns; it is not an AI-detector bypass tool or a factual-verification substitute. In Pi, invoke `/skill:humanizer`; in Codex, invoke `$humanizer`. For academic evidence and citations, continue to use the academic writing and literature review skills.

### Other harnesses

Pi is the default target. Skills can also be installed without configuring Pi:

```bash
./scripts/bootstrap.sh --agent codex
./scripts/bootstrap.sh --agent claude
./scripts/bootstrap.sh --agent pi,codex
./scripts/bootstrap.sh --dest <directory>
```

| Agent | Skills directory | Home override |
| --- | --- | --- |
| Pi | `~/.pi/agent/skills` | `PI_CODING_AGENT_DIR` |
| Codex | `~/.codex/skills` | `CODEX_HOME` |
| Claude Code | `~/.claude/skills` | — |

## Repository layout

- `pi-config/` — portable Pi settings patches and extension configuration.
- `pi-packages.json` — pinned Pi CLI and package versions.
- `skills/` — personal skills maintained in this repository.
- `external/` — upstream skill collections tracked as submodules.
- `skill-sources.json` — enabled sources, paths, and exclusions.
- `scripts/` — bootstrap, installation, source-management, and validation tools.
- `tests/` — installer and configuration regression tests.
- `SKILLS.md` — generated catalog of the authoritative default install set.
- `THIRD_PARTY.md` — upstream projects consulted when adapting skills.

## Adding a skill

Create a personal skill under `skills/<skill-name>/` with a `SKILL.md`, then validate it:

```bash
python3 scripts/validate-skills.py
```

Add an upstream skill collection as a submodule and register it:

```bash
python3 scripts/add-skill-source.py <name> <repo-url> [--recursive | --skills-path <path>]
./scripts/bootstrap.sh --dry-run
```

Use default discovery for `skills/*`, `--recursive` for nested skill folders, `--skills-path .` when the repository root is one skill, or `--skills-path <dir>` for a specific subdirectory.

## Security boundary

Before committing Pi configuration:

1. keep credentials in `auth.json`, environment variables, or an external secret manager;
2. reference secrets from MCP/custom-provider config through environment variables rather than literals;
3. check `git status` and the staged diff for tokens, cookies, private URLs, and machine-specific paths;
4. never force-add files ignored by the Pi security rules in `.gitignore`.
