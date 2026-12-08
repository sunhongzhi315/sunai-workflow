# SunAI Workflow

[English](README.md)

SunAI Workflow 帮助维护者和编码助手把需求、测试、评审和 GitHub PR 连起来。轻量变更用简短计划，跨模块或涉及公开契约的变更补充设计。风险可以单独增加验证步骤。

## 60 秒演示

![已评审提交通过审计，改一行后被拦截，恢复文件后再次通过](assets/review-drift.gif)

## 安装并运行示例

需要 macOS 或 Linux、Python 3.11 及以上版本、Git 2.31 及以上版本。

```sh
git clone https://github.com/sunhongzhi315/sunai-workflow.git
cd sunai-workflow
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --no-deps .
sh examples/quickstart.sh
```

示例在临时仓库中完成测试、评审和提交核验，再故意改一行代码，展示旧证据如何失效。恢复已评审文件后，最后输出 `"complete": true`。详见[评审后改了一行的演示](examples/review-drift.md)。

## 在自己的项目中使用

1. 用 `sunai doctor` 检查当前工作树和 Git。用 `sunai classify` 根据变更规模、负责人、契约变化及是否独立发布选择 `lite`、`delta` 或 `full`。按需加上安全、兼容或集成风险。
2. 把计划和验收标准写入仓库。运行 `sunai start`，通过 `--spec` 指定计划文件，并用 `--scenario` 声明测试场景。
3. 对每个行为场景，用同一条测试命令执行 `sunai tdd` 的 red、green、refactor。用 `sunai check` 执行项目要求的测试、构建、lint 或专项检查。
4. 从 `sunai status` 取得候选哈希。检查变更范围、验收条件和回归风险，用 `sunai review` 记录实际评审人和结论。
5. 运行 `sunai audit`。如果文件有改动，按提示刷新受影响的测试和评审。提交前对照暂存区，提交后用 `sunai audit <change> --commit HEAD` 核对提交是否与已评审文件一致。打开 PR 后查看 GitHub CI 对相应提交的检查结果。

运行记录和日志保存在当前工作树的 Git 元数据目录。候选哈希覆盖 Git 可见的工作区文件，包括还未暂存的新文件。Git 忽略的文件、环境变量和外部依赖需要由项目测试或 GitHub CI 另外验证。

命令示例、适用范围和贡献方式见 [English README](README.md)。编码助手可以使用仓库附带的 [SunAI Workflow 技能](skills/sunai-workflow)。
