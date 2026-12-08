# 评审通过后改了一行，怎么发现？

The quickstart demonstrates how SunAI finds a mismatch between a reviewed
commit and a working copy. Follow the [installation steps](../README.md#try-it-in-a-temporary-repository)
and run the example command below.

## 场景

一个求平均值的函数需要支持空列表，约定返回 `0`。修复通过测试并完成评审。提交后，有人把空列表的返回值从 `0` 改成了 `1`。交付前，用 SunAI 核对这次改动有没有对应的测试和评审记录。

## 如何运行

在安装了 SunAI 的环境中，从工程根目录运行以下命令。

```sh
sh examples/quickstart.sh
```

脚本在临时 Git 仓库中运行。它依次记录失败测试、修复后的测试、重构后的测试和评审，再执行 `sunai audit empty-input --commit HEAD`。

| 操作 | 结果 |
| --- | --- |
| 提交已测试、已评审的版本 | 审计通过 |
| 把空列表的返回值改为 `1`，再次审计 | 审计返回退出码 `1`，指出场景测试、整体验证和评审需要刷新，工作区也与待交付提交不一致 |
| 恢复已评审的文件 | 审计再次通过，最终 JSON 中的 `"complete"` 为 `true` |

## 60 秒演示顺序

1. 展示空列表应返回 `0`，运行上面的命令。
2. 停在 `Reviewed commit: audit passed.`，说明已提交的版本和评审对应的文件一致。
3. 展示 `Edited file: audit blocked.` 以及后面的待补项。说明交付前如果确实要保留新改动，需要重新验证和评审。
4. 展示恢复后输出的 `"complete": true`，结束演示。
