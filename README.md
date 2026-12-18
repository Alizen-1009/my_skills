# my_skills

## New machine setup

在新的 macOS 或 Linux（glibc）机器上安装 **Pi、Codex CLI、Google Antigravity CLI（`agy`）**，三个工具共享一份技能。支持 arm64 和 x86_64。先确保有 Bash、Git、curl、tar 和 `shasum` 或 `sha256sum`，能访问 GitHub、npm 和官方下载站。全新 Mac 如提示安装 Command Line Tools，请先完成系统安装。

```bash
git clone https://github.com/Alizen-1009/my_skills.git && cd my_skills && ./setup.sh
```

已经克隆过就运行 `./setup.sh`。只看计划用 `./setup.sh --dry-run`，无需 Python、Node 或网络。**不要用 sudo**。安装完成后开一个新终端，分别登录：

| 工具 | 首次使用 | 技能示例 |
| --- | --- | --- |
| [Pi](https://pi.dev/) | `pi`，然后输入 `/login openai-codex` | `/skill:humanizer` |
| [Codex CLI](https://developers.openai.com/codex/skills/) | `codex login`，然后 `codex` | `$humanizer` |
| [Antigravity CLI](https://antigravity.google/docs/skills/) | `agy`，按提示登录 | `/humanizer` |

安装器不会导入账号、密钥、浏览器 Cookie、会话或信任记录。可选的 API、Office、GPU 环境和个别技能的依赖不随 CLI 安装。

### 更新方式

```bash
git pull --ff-only && ./setup.sh
```

| 内容 | 每次运行 `setup.sh` 时的策略 |
| --- | --- |
| Pi、Codex | 优先检查 `PATH` 上已有版本（不降级）；缺少或过旧时读取 npm `latest` 稳定版本号并直接安装/更新到当前可写的全局 npm（全局不可写时才落到 `~/.local/share/my-skills/bin`）。若由 npm 之外的方式管理且过旧，会提示跳过而不装重复副本。 |
| `agy` | 优先检查 `PATH` 上已有版本；过旧且为可写普通文件时，使用 [Google 安装器](https://antigravity.google/cli/install.sh) 的平台清单校验 SHA-512 与 `--version` 后原地替换；全新机器则装到 `~/.local/share/my-skills/bin/agy`。 |
| Python、Node | 复用 Python ≥3.12、Node ≥24.15.0 和 npm；缺少或过旧时，Python 用 uv 装 3.13，Node 若检测到 `nvm` 则直接 `nvm install 26.15.0 --reinstall-packages-from=current`，否则补齐按 SHA-256 校验的 Node 26.15.0 LTS。 |
| 个人技能 | 取当前仓库 `skills/` 的内容。 |
| 上游技能 | [skill-sources.json](skill-sources.json) 的 `setup_ref` 控制更新：`HEAD` 跟随默认分支，仅限明确列出的技能；`stable-tag` 选最高 `vX.Y.Z` 正式版；未指定的来源使用已提交的子模块版本。目录缺失、重复名称或不安全的链接会中止安装。 |
| Pi 扩展与配置 | 使用 [pi-packages.json](pi-packages.json) 的固定版本和 `pi-config/`。扩展可以执行代码，不在每次安装时自动更换版本。 |

新机模式会联网获取未经逐次人工审核的更新，**不是同一版本的精确复现**。Matt Pocock 和 Supervisor 暂时固定，避免丢失三个技能和意外切换许可，见 [UPSTREAM_REVIEW.md](UPSTREAM_REVIEW.md)。仓库没有后台更新任务；工具自带的更新机制另计。

### 本机会改哪些文件？

- `~/.local/share/my-skills/` 保存按提交缓存的上游源码和 `skills.json` 校验记录；仅在缺少兼容运行时、全局 npm 不可写或首次安装 `agy` 时，才会在其中放置专用运行时或 CLI。安装时打印实际提交，不移动仓库内子模块。
- `~/.agents/skills/` 是三个工具共同读取的目录。只刷新本脚本安装且未改动的副本；遇到旧机器已有的目录、链接、手改或新增文件会提示 `[SKIP]`，不删除已移出清单的旧技能。其他目录里的同名技能可能优先生效。迁移已有机器时先备份、核对，不要直接 `--force`。
- `~/.pi/agent/` 保存 Pi 扩展和合并后的设置，支持 `PI_CODING_AGENT_DIR`。Codex 和 `agy` 的账号和配置不由本仓库管理。
- 仅当 `~/.local/share/my-skills/bin` 或 `node/bin` 实际安装了文件时，才会在 Bash/Zsh 的 `.bashrc` 或 `.zshrc` 末尾添加对应 `PATH`（已有完整环境时不改动 shell 配置）。若想自行管理，运行 `MY_SKILLS_NO_PROFILE=1 ./setup.sh`。

如果不想跟随上游，使用下面的[固定版本安装](#repository-bootstrap)替代新机模式。不要同时向多个目录装一份相同的技能。

## 三层维护分工

按**谁维护、改哪里**划分，完整清单见 [SKILLS.md](SKILLS.md)。三层不代表调用顺序，也不改变技能的[触发方式](SKILL_TRIGGERS.md)。

| 层级 | 维护内容 | 修改入口 |
| --- | --- | --- |
| [L1 个人技能](SKILLS.md#l1-个人技能) | 自己定义的科研方法、审查标准和技能编写规则，例如 `literature-review`、`blast-radius` | 直接修改 [skills/](skills/)，运行 `python3 scripts/validate-skills.py` |
| [L2 上游扩展](SKILLS.md#l2-上游扩展) | 复用他人维护的 AI Infra、文档处理、写作等技能，例如 `llm-torch-profiler-analysis`、`humanizer` | 在 [skill-sources.json](skill-sources.json) 筛选，审核后更新 [external/](external/) 的子模块版本，不改上游副本 |
| [L3 Pi 运行环境](#managed-pi-packages) | Pi CLI、搜索、MCP、子代理、上下文压缩及界面 | 在 [pi-packages.json](pi-packages.json) 固定版本，在 [pi-config/](pi-config/) 管理可移植配置 |

L1 可以借助 L2 和 L3，但不要把特定上游技能或 Pi 插件写成必需步骤。例如，`literature-review` 可以用搜索工具发现论文，也可以直接核查用户提供的原文。若只能读到摘要，应标明核查范围。

[last30days](#last30days) 属于 L2，[Context Mode](#context-mode) 属于 L3，均不作为 L1 的必需依赖。下面是固定版本安装和维护说明。

## Repository bootstrap

`./scripts/bootstrap.sh` is the separate Pi-only workflow for a reviewed repository snapshot. It does not install Codex or `agy`. It uses the existing npm prefix and does not install Python or Node.

| Resource | Repository source | Installed location |
| --- | --- | --- |
| Pi CLI | `piVersion` in `pi-packages.json` (keeps an already newer Pi) | global npm installation |
| Portable Pi settings | `pi-config/settings.patch.json` | merged into `~/.pi/agent/settings.json` |
| Extension configuration | `pi-config/` | matching paths under `~/.pi/agent/` |
| Pi packages | `pi-packages.json` | managed by `pi install` |
| Personal skills | `skills/` | `~/.pi/agent/skills/` by default |
| Upstream skills | `external/` + `skill-sources.json` | `~/.pi/agent/skills/` by default |

Bootstrap uses the recorded direct package versions and Git revisions. To reproduce the exact CLI version on a host with a newer Pi, use a separate clean npm prefix.

## What is not synchronized

The following remain local and must never be committed:

- `~/.pi/agent/auth.json` and API keys;
- session history and compaction artifacts;
- `trust.json`, package caches, cloned package contents, and model-catalog caches;
- machine-specific absolute skill paths;
- secrets embedded in MCP or custom-provider configuration.

On a new machine, authenticate separately with `/login`. The default configuration currently uses `openai-codex`, so run `/login openai-codex` when required.

### Bootstrapping the repository snapshot

Prerequisites:

- Git;
- Python `3.9` or newer for installation; `3.12` or newer to run [last30days](#last30days);
- Node.js `22.19.0` or newer for Pi; `24.15.0` or newer for [Context Mode](#context-mode);
- npm available on `PATH`.

```bash
git clone --recurse-submodules https://github.com/Alizen-1009/my_skills.git
cd my_skills
./scripts/bootstrap.sh
```

Bootstrap performs these steps:

1. checks out the recorded submodule revisions;
2. installs the pinned Pi CLI when missing or older, without modifying its source files;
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

### Updating the repository snapshot

For the Pi-only workflow:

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

L3 is managed separately from the skill catalog. Run `python3 scripts/install-pi.py --list` for the CLI pin and `python3 scripts/install-pi-packages.py --list` for enabled packages and their exact sources.

| Role | Packages |
| --- | --- |
| Search and tool access | `pi-web-access`, `pi-mcp-adapter` |
| Local tool-output indexing and retrieval | [`context-mode`](#context-mode) |
| Goals, planning and delegation | `pi-goal-runtime`, `@narumitw/pi-plan-mode`, `@tintinweb/pi-subagents` |
| Interface and side questions | `pi-zentui`, `@narumitw/pi-btw` |

Skills shipped by these packages belong to L3 and are not counted again in L1 or L2.

Pi 1.10.0 checks the projected context between tool batches and the next response in `prepareNextTurn`. The private Pi 0.84.2 patch is retired. Native compaction reserves 64,000 tokens and keeps the most recent 50,000. Do not add a second compactor. Restart Pi after an upgrade.

`pi-mcp-adapter` disables Pi's built-in MCP on first load to avoid duplicate `/mcp` commands. If you remove the adapter, re-enable built-in MCP in `pi config`. The current `pi-goal-runtime` loads but still warns about host packages declared as direct dependencies; see [the upgrade notes](UPSTREAM_REVIEW.md).

### Context Mode

[Context Mode](https://github.com/mksglu/context-mode) is installed from its pinned npm release as a native Pi package (Elastic License 2.0). It provides its own `ctx_*` tools and hooks; do not also register an MCP server or a second compactor. Pi still owns compaction. The hosted Gateway is not configured.

- `--list` shows the pin. If `node --version` is below `minNode` or cannot be verified, bootstrap reports `[SKIP]` for this package only. It does not switch Node or uninstall an existing copy. Switch to a supported Node and rerun `./scripts/bootstrap.sh`, then restart Pi.
- Try `/skill:ctx-stats` after a large tool result. `/skill:ctx-doctor` can check the registry. To upgrade, review the release and its `engines.node`, edit the pin and `minNode` together in [pi-packages.json](pi-packages.json), then preview bootstrap. Avoid `/skill:ctx-upgrade`, which bypasses repository pins.
- The plugin can replace large tool results with excerpts and stores prompts, events and indexed content locally under `~/.context-mode/`. Use `ctx_purge` for scoped cleanup. For sensitive work, start Pi with `--no-extensions` to disable all discovered extensions, or disable the package through `pi config` before use. `ctx_execute` runs with your user permissions; output isolation is not an OS security sandbox.

## Skills

Local skills live under `skills/`. Upstream skill repositories are Git submodules under `external/` and are filtered by `skill-sources.json`.

The standalone `install-skills.py` command and `scripts/bootstrap.sh` copy skills into the target directory by default, including the contents of linked supporting files. Installed skills are standalone: after installation finishes, you can delete this repository without breaking them. Repository changes do not automatically update installed copies. To replace existing copies intentionally, run `python3 scripts/install-skills.py --agent pi --force` before deleting the repository. Existing symlinks to the current source skills are automatically converted to copies; unrelated destinations are preserved unless `--force` is supplied.

For an explicitly linked development setup only, use `python3 scripts/install-skills.py --agent pi --mode symlink` and keep the repository on disk.

The default set favors specialist workflows over generic always-triggered coding instructions. See [the Astra instruction audit](INSTRUCTION_AUDIT.md) for sources, exclusions, and remaining package-level constraints. An initialized source may remain enabled with every skill explicitly excluded so the installer can prune its old managed links safely.

List the default skill set or inspect one layer. The installer applies the `local` (L1) and `git-submodule` (L2) filters **for display only**, after resolving duplicate names in manifest order. Both views require the same initialized sources as the full list.

```bash
python3 scripts/install-skills.py --list           # L1 + L2
python3 scripts/install-skills.py --list personal  # L1
python3 scripts/install-skills.py --list upstream  # L2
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

### last30days

[Last30Days](https://github.com/mvanhorn/last30days-skill) is pinned as `external/last30days-skill`. The allowlist installs only `skills/last30days`, including its Python engine and references. Copy mode also includes the repository's MIT `LICENSE`. Bootstrap does not run the setup wizard, wire plugin hooks, install optional tools, or authenticate to providers.

```text
/skill:last30days 最近 30 天 vLLM 和 SGLang 的公开社区讨论有哪些？请附原始链接。
```

Run with Python 3.12+. Check the [upstream permission notes](external/last30days-skill/skills/last30days/SKILL.md#security--permissions) before first use. Queries leave the machine; some sources use paid APIs. Confirm any additional installs, browser access or publishing separately. Keep `~/.config/last30days/.env`, cookies, local databases and saved briefs out of Git. Treat community reports as leads, not as verified evidence.

### AI infrastructure upstream

`external/ai-infra-auto-driven-skills` tracks [BBuf/AI-Infra-Auto-Driven-SKILLS](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS). Its explicit allowlist enables ten skills covering serving benchmarks, capacity planning, profiler analysis, model compute/architecture, SGLang Day-0 support, incident triage, and model PR history. Root-recursive discovery includes both the nested Day-0 skill and the root-level history knowledge base. The installer uses the history directory name `model-pr-optimization-history`; upstream declares its skill name as `model-pr-history-knowledge`.

The video skill remains available in the submodule but is not enabled by default: it requires a substantial toolchain and prescribes self-modification and upstream PR submission. Do not edit upstream copies or perform external submissions without authorization.

**Portability exception:** unlike self-contained skills, this collection contains cross-directory references and commands that assume the upstream repository layout. Keep the complete submodule checkout (or `~/.local/share/my-skills/sources/<revision>/ai-infra-auto-driven-skills/` for `setup.sh`), resolve references there, and adapt command working directories rather than assuming installed copies contain every referenced resource. GPU/framework environments and optional Python dependencies are provisioned separately; installation does not run upstream scripts. Only replay trusted incident dumps in an isolated, authorized environment, and review model-code trust and server exposure before running benchmarks.

The reviewed revision has no tracked LICENSE file despite plugin metadata referring to one. This submodule registration does not establish redistribution permission; clarify licensing before redistributing its content.

### Humanizer upstream

`external/humanizer` tracks [blader/humanizer](https://github.com/blader/humanizer) as a pinned submodule (MIT, Copyright (c) 2025 Siqi Chen). The root-level `SKILL.md` is installed as `humanizer`, with its license and OpenAI skill metadata retained. Upstream files are kept unchanged; no separate Pi package installation is needed.

Use it to rewrite AI-sounding prose while preserving meaning and matching a supplied writing sample. It checks 26 writing patterns; it is not an AI-detector bypass tool or a factual-verification substitute. In Pi, invoke `/skill:humanizer`; in Codex, invoke `$humanizer`. For academic evidence and citations, continue to use the academic writing and literature review skills.

### Other harnesses

For `scripts/bootstrap.sh`, Pi is the default target. Install skills only for another harness without provisioning its CLI:

```bash
./scripts/bootstrap.sh --agent codex
./scripts/bootstrap.sh --agent agy  # shared directory, also visible in Pi and Codex
./scripts/bootstrap.sh --agent claude
./scripts/bootstrap.sh --agent pi,codex
./scripts/bootstrap.sh --dest <directory>
```

| Agent | Skills directory | Home override |
| --- | --- | --- |
| Pi | `~/.pi/agent/skills` | `PI_CODING_AGENT_DIR` |
| Codex (legacy target) | `~/.codex/skills` | `CODEX_HOME` |
| `agy` (shared target) | `~/.agents/skills` | — |
| Claude Code | `~/.claude/skills` | — |

## Repository layout

- `pi-config/` — portable Pi settings patches and extension configuration.
- `pi-packages.json` — pinned Pi CLI and package versions.
- `skills/` — personal skills maintained in this repository.
- `external/` — upstream skill collections tracked as submodules.
- `skill-sources.json` — enabled sources, paths, and exclusions.
- `scripts/` — bootstrap, installation, source-management, and validation tools.
- `tests/` — installer and configuration regression tests.
- `SKILLS.md` — generated L1/L2 skill catalog and links to the L3 runtime configuration.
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
