# SunAI Workflow

[English](README.md)

SunAI Workflow 帮助维护者和编码助手把需求、测试、评审和 GitHub PR 连起来。轻量变更用简短计划，跨模块或涉及公开契约的变更补充设计。风险可以单独增加验证步骤。

## 60 秒演示

![已评审提交通过审计，改一行后被拦截，恢复文件后再次通过](assets/review-drift.gif)

## 一键运行演示

需要 macOS 或 Linux、Python 3.11+、Git 2.31+，以及 [uv](https://docs.astral.sh/uv/getting-started/installation/)。

```sh
uvx --from https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl sunai demo
```

示例在临时仓库中完成测试、评审和提交核验，再故意改一行代码，展示旧证据如何失效。恢复已评审文件后，最后输出 `"complete": true`。详见[评审后改了一行的演示](examples/review-drift.md)。

## 接入自己的项目

在目标项目的 Git 工作树内执行。

```sh
uvx --from https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl sunai init
```

命令把技能装到 `.agents/skills/`，把规则和模板装到 `.sunai/`，遇到同路径内容冲突会先报错。把 `.sunai/templates/AGENTS.md` 中适用的说明合入项目规则即可。

如果以后要直接运行 `sunai`，或让编码助手调用它，请把 CLI 安装到命令搜索路径。

```sh
uv tool install https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl
```

如果 uv 提示工具目录未加入 `PATH`，运行 `uv tool update-shell` 后重新打开终端。

## 用工作流完成一次变更

1. 用 `sunai doctor` 检查当前工作树和 Git。用 `sunai classify` 根据变更规模、负责人、契约变化及是否独立发布选择 `lite`、`delta` 或 `full`。按需加上安全、兼容或集成风险。
2. 把计划和验收标准写入仓库。运行 `sunai start`，通过 `--spec` 指定计划文件，并用 `--scenario` 声明测试场景。
3. 对每个行为场景，用同一条测试命令执行 `sunai tdd` 的 red、green、refactor。用 `sunai check` 执行项目要求的测试、构建、lint 或专项检查。
4. 从 `sunai status` 取得候选哈希。检查变更范围、验收条件和回归风险，用 `sunai review` 记录实际评审人和结论。
5. 运行 `sunai audit`。如果文件有改动，按提示刷新受影响的测试和评审。提交前对照暂存区，提交后用 `sunai audit <change> --commit HEAD` 核对提交是否与已评审文件一致。打开 PR 后查看 GitHub CI 对相应提交的检查结果。

运行记录和日志保存在当前工作树的 Git 元数据目录。候选哈希覆盖 Git 可见的工作区文件，包括还未暂存的新文件。Git 忽略的文件、环境变量和外部依赖需要由项目测试或 GitHub CI 另外验证。

工作流按变更分 Lite、Delta、Full 三档，分别使用对应的需求、设计、任务、测试、评审和交付技能。工作流包同时提供 [Skills](skills/)、[共享规则](rules/) 和 [变更模板](templates/)。

`sunai start` 可以用 `--artifact` 冻结评审通过的提案和设计文件。需要验证数据或权限隔离时，用 `--risk isolation` 加入对应检查。完整阶段、职责和示例见[工作流指南](docs/workflow.md)。

需要自动化时，可以冻结项目检查配置，限制候选文件范围，导入评审回执，或启用提交和推送前检查。见[执行脚本与 Git Hooks](docs/automation.md)。

需要恢复运行、按阶段加载规则、核验交付凭证或合并前检查时，见[工作流生命周期与交付凭证](docs/lifecycle.md)。

命令说明和贡献方式见 [English README](README.md)。
