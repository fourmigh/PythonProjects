# Lemo-Opuscar 影片生成器

Windows 桌面外壳：选一个视觉风格、写一段主题，剩下的交给本机 `opencode` CLI，按 Lemo 的制作流程直接出片。

- 上游项目：[lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) —— 风格规则、`core/` 渲染、`AGENTS.md` 导演流程都在那边
- 风格画廊：<https://lemomo-ai.github.io/lemo-opuscar/>
- 本目录只是封装层（`main.py` + `lemo/`）：负责环境准备、收集参数、调用 opencode、展示日志与成片，不包含上游代码

## 工作流程

1. **检测环境**：Git、Git Bash、Node.js、npm、uv、ffmpeg、opencode CLI、Lemo 仓库、Lemo 依赖
2. **一键准备**：缺什么装什么——下载 OpenCode CLI 与 ffmpeg，稀疏克隆 Lemo 仓库到 `repo/`，用 uv 建 Python 3.12 虚拟环境，装 npm / Playwright Chromium / Python 依赖
3. **填表出片**：把「风格 + 主题 + 时长 + 画幅 + 语言 + 旁白」拼成提示词，执行 `opencode run --model … --auto --dir <repo>`
4. **模型导演**：模型读 `AGENTS.md`、`DIRECTOR.md`、`TECHNIQUE.md`、`styles/<slug>/STYLE.md`，自行完成分镜、渲染、合成
5. **落盘**：成片输出到 `repo/films/<项目名>/*.mp4`

## 快速开始

要求：Windows 10/11、能联网、磁盘留出几 GB（首次下载数百 MB）。本机需有 `git`；Python 用系统自带的即可（`启动.bat` 会优先用 `py -3`，否则退回 `python`）。

```bat
启动.bat
```

或者：

```bat
python main.py
```

首次打开后：

1. 看「环境」面板，点 **一键准备**，等进度条走完（几分钟，视网络）
2. **刷新模型**，在下拉框里选一个模型
3. 选风格、写主题、设时长/画幅/语言，填项目名
4. 点 **开始生成**，等日志跑完；结束后可直接「播放成片」或「打开成片文件夹」

## 界面说明

| 区块 | 作用 |
| --- | --- |
| 环境 | 9 项自检（绿=就绪、红=缺失），点单项可看详情路径；「一键准备」「重新检测」 |
| 影片 | 风格（11 类共 59 种）、主题/故事（≤6000 字）、时长 15–90 秒、画幅 16:9 / 9:16 / 1:1、语言 中文 / English、中文旁白开关、项目名、模型 |
| 日志 | opencode 的完整输出；单支影片通常 30–60 分钟，token 消耗较大 |
| 状态栏 | 运行计时、打开成片文件夹、播放成片 |
| 设置 | 手动指定仓库/工具目录、opencode、ffmpeg、Git Bash、uv 路径；「更新仓库」执行 `git fetch + reset` |

项目名只允许小写字母、数字和连字符，它会直接变成 `repo/films/` 下的目录名。模型不写死在配置里，每次生成都要手选。

## 命令行

无界面也能跑，便于排查：

```bat
python main.py --check                          :: 只检测环境，缺失项标 MISS，缺项时返回码 1
python main.py --bootstrap                      :: 无界面准备环境
python main.py --smoke --model <模型名>          :: 用指定模型做一次最小可用性验证
python main.py --help
```

## 目录结构

| 路径 | 内容 |
| --- | --- |
| `main.py` | tkinter 界面、事件循环、任务调度 |
| `lemo/config.py` | 配置读写（`config.json`），路径与取值范围 |
| `lemo/environment.py` | 环境检测、下载安装、克隆仓库、虚拟环境、依赖、更新仓库 |
| `lemo/runner.py` | 拼 `opencode run` 命令、流式读日志、找成片 |
| `lemo/prompt.py` | 提示词模板（风格约束、工作方式、自检要求） |
| `lemo/styles.py` | 59 种风格的名称、分类与 slug |
| `config.json` | 本机配置（路径、上次的主题/风格等），可删，删后自动重建 |
| `repo/` | Lemo 上游仓库的稀疏克隆（`--filter=blob:none`，跳过 demo 与文档图片） |
| `tools/` | 自动下载的 `opencode/`、`ffmpeg/`，以及 `shims/`（python、python3、pip3 转发到仓库内的 .venv） |
| `data/` | 独立数据库 `opencode.db`，与桌面版 opencode 隔离，避免锁冲突 |
| `logs/` | 运行日志目录 |

## 已知限制

- **模型决定成片质量**：Lemo 的风格是围绕 Claude Opus 5.5 调的，换用其他模型时风格还原度会下降，程序启动日志里也这么提示。
- **必须手选模型**：环境就绪后才拉取模型列表；独立 CLI 可能不列出 `opencode-go` 订阅模型。
- **耗时与费用**：单支影片 30–60 分钟，token 消耗明显，生成期间需要保持程序与网络连接。
- **中断**：点「停止」或关闭窗口会终止子进程，未完成的文件保留在项目目录里。
- **风格依赖仓库**：环境检测只认 `AGENTS.md` 与 `core/render` 是否存在，风格计数（应为 59）只作展示；若某个 `styles/<slug>/STYLE.md` 缺失不会被拦下，但提示词要求模型读它，缺失时成片容易走样。用「设置 → 更新仓库」可拉齐。
- **仅 Windows**：界面用了 `tkinter` + `os.startfile` + `CREATE_NO_WINDOW`，脚本侧还依赖 Git Bash 与 PATH shim，没有做跨平台适配。

## 常见问题

**环境一直不就绪？** 逐项点开看路径。缺 `opencode` 或 ffmpeg 就点「一键准备」；缺 Git Bash 需先安装 Git for Windows；缺 uv 会在准备阶段尝试 `pip install --user uv`。

**`git clone` 失败？** 多为网络/代理问题，仓库地址是 `https://github.com/lemomo-ai/lemo-opuscar.git`，可先在本机确认能访问。

**模型列表是空的？** 说明 opencode 未登录或无网络。先在终端跑一次 `opencode` 完成登录，再回来点「刷新模型」。

**成片在哪？** `repo/films/<项目名>/` 下找 `*.mp4`；界面的「打开成片文件夹」直接定位过去。

**改了上游想同步？** 设置里点「更新仓库」，等价于 `git fetch --depth 1 origin main` + `git reset --hard FETCH_HEAD` + 重新稀疏检出，会覆盖 `repo/` 里的本地改动。

---

本 README 依据当前代码整理（`main.py`、`lemo/*.py`）；界面与行为若与本文不一致，以代码为准。上游代码与其许可见 `repo/` 内的 `LICENSE`。
