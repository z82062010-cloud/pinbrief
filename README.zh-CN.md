# Pinbrief · 只交接依据仍一致的项目说明

[English](README.md) · [格式与状态](docs/format.md) · [试用记录](docs/field-test.md)

假设你维护正式版和试验版。昨天的交接写着“运行 npm test，验证 CSV 发布”。今天有人改了测试入口，导出函数还没动。下一位开发者只应拿到仍有依据的 CSV 格式说明。测试入口和依赖它的发布步骤都需要再看一眼。

Pinbrief 从你写的简短说明中筛选，按版本输出，能接到任何能读标准输出的工具。全程本地运行，不需要 Git、模型、账号或 API 密钥。它只知道选定依据有没有变化，无法保证说明本身正确。

## 30 秒看懂它的作用

准备好 Python 3.12 或更高版本。在终端运行下面三条命令。

```sh
git clone https://github.com/z82062010-cloud/pinbrief.git
cd pinbrief
python -m pinbrief demo
```

演示会在临时目录里改一次测试命令。你会看到测试说明过期，发布步骤随之暂停，导出格式仍可用。单独确认测试说明后，发布步骤仍需复核。整个过程不会执行 npm，也不会修改你的项目。

## 用随附样例手动试一次

需要 Python 3.12 或更高版本。在源码目录打开终端，直接运行，无需安装。

```sh
python -m pinbrief --root examples/release check
python -m pinbrief --root examples/release brief --scope stable --query 导出
python -m pinbrief --root examples/release brief --scope pilot
```

在样例副本的 `commands.json` 中，把 `stable.test` 从 `npm test` 改成 `npm run unit`。再执行前两条命令。`stable-test` 显示 `changed`，`release` 显示 `blocked`。正式版摘要只保留 `format`。此时退出码 1 符合预期。试验版不受影响。

恢复原值就能重现实验。如果改动要保留，先核对新命令，修改 `pinbrief.json` 的说明，再逐条确认。只确认上游后，发布说明会从被阻塞变为待复核，仍不会进入摘要。

```sh
python -m pinbrief --root examples/release review stable-test
python -m pinbrief --root examples/release review stable-test --write
python -m pinbrief --root examples/release check
python -m pinbrief --root examples/release review release --write
```

## 装到自己的环境

下载离线 wheel 后，在它所在目录执行。建议使用独立虚拟环境。安装后在项目目录使用 `pinbrief`。若终端找不到命令，可以用同一个解释器运行 `python -m pinbrief`。

```sh
python -m pip install --no-index pinbrief-0.1.0-py3-none-any.whl
pinbrief --version
```

也可在源码目录执行 `python -m pip install .`，构建时可能联网下载 setuptools。尚未发布到 PyPI。

对带有 `package.json` 的项目，运行 `pinbrief init` 可生成常用脚本的待审说明。不会运行任何脚本，不会自动确认。打开 `pinbrief.json`，改成对接手人有用的句子。以下命令假定项目有 test 脚本，其他条目需要分别核对。

```sh
pinbrief init
pinbrief check
pinbrief review npm-test --write
pinbrief brief --scope main --json
```

其他项目可照着 [示例清单](examples/release/pinbrief.json) 手写。每条说明有唯一 ID、适用范围、正文和依据。依据可以是完整文本文件、JSON 字段、Python 函数或同范围内的其他说明。建议先挑三条最容易出错的说明。将清单和锁文件一起评审。不要把私密资料写进清单。

## 交给 Agent 使用

建议让接手者运行 `pinbrief brief --scope stable`，只把标准输出作为参考。退出码 0 表示完整，1 表示仍有省略或待审项目，2 表示参数或配置等错误。用 `pinbrief check --json` 查原因。不要把自动确认写入 CI。

旧摘要不会被远程撤回。每次交接前重新运行。若项目里存在不同版本，明确选择对应的 scope。当前没有自动读取聊天、后台同步、语义纠错或强制客户端采纳功能。详见 [安全说明](SECURITY.md)。
