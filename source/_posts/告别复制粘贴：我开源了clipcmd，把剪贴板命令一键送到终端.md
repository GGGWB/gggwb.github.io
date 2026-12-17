---
title: 告别复制粘贴：我开源了 clipcmd，把剪贴板命令一键送到终端
date: 2026-07-07 16:00:00
tags:
  - macOS
  - 效率工具
  - 开源
  - Swift
  - AI编程
categories:
  - 技术教程
  - 生产力
---

用 Claude Code、Codex、ZCode 这类 AI 编程工具时,有个反复出现的烦人场景:

> AI 给出一段命令 → 我得 **复制 → 切到终端 → 粘贴 → 回车**,四步。

一天几十次,心流被频繁打断。市面上能"把命令发到终端"的工具要么是 GUI App(占内存、要授权一堆权限),要么是某个启动器的插件(绑死生态)。

今天介绍我开源的小工具 **clipcmd** —— 一个把这件事压成**两步**(复制 + 按快捷键)的 macOS 命令行工具,纯 Swift 写的,1.7MB 单文件,装完即用。

- **GitHub**: <https://github.com/GGGWB/clipcmd>

## ✨ 为什么不用现成方案?

一开始我想过几个方向,都有各自的硬伤:

| 方案 | 问题 |
|---|---|
| 菜单栏剪贴板 App | 常驻 100MB+ 内存,要做 GUI 工程 |
| Raycast / Alfred 工作流 | 绑死启动器生态,非用户得先装个 launcher |
| Automator 右键服务 | 要点右键进子菜单,比快捷键慢 |
| 直接改 AI 工具的输出 | 每个 AI 工具都得改一遍,不可控 |

我想要的是一个**足够轻、足够通用、不绑生态**的方案。clipcmd 的设计就是冲着这三点去的:

1. **超轻量** —— 单文件原生二进制,冷启动 8ms,零运行时依赖
2. **CLI 核心 + 可选触发壳** —— 快捷键/右键/命令行任选,不绑死任何工具
3. **复用系统已有授权** —— 装完即用,不用逐个权限弹窗点过去

## 🚀 快速上手

### 1. 安装

```bash
brew tap GGGWB/clipcmd https://github.com/GGGWB/clipcmd
brew install clipcmd
```

> 首次会提示 untrusted tap,执行 `brew trust GGGWB/clipcmd` 即可(Homebrew 安全机制)。没装 brew 也可以从源码编译,见 GitHub README。

### 2. 配置快捷键

```bash
curl -fsSL https://raw.githubusercontent.com/GGGWB/clipcmd/master/scripts/setup-skhd.sh | bash
```

脚本会自动装 [skhd](https://github.com/koekeishiya/skhd)(macOS 上最轻的快捷键守护进程,几 MB 内存)、配置好快捷键、引导你授予「辅助功能」权限。

### 3. 用起来

复制任意命令 → 按 `Cmd + Shift + T` → 命令直接在 iTerm2 执行。

```
你复制的命令        你按的键           结果
─────────────────────────────────────────────────────
git push       →  Cmd+Shift+T  →  🖥️ 终端执行
npm run dev    →  Cmd+Shift+T  →  🖥️ 同一窗口继续执行
```

我配了两个快捷键,对应两种使用场景:

| 快捷键 | 行为 | 场景 |
|---|---|---|
| `Cmd + Shift + T` | 在**当前** iTerm2 窗口追加执行 | 多行命令顺序跑(`cd …` 后接 `npm …`) |
| `Cmd + Shift + O` | **新开** iTerm2 标签执行 | 开新任务 |

## 🛡️ 一个让人纠结的设计:要不要识别命令?

最早我做的是**白名单**——列了一堆常见命令(`git`/`npm`/`docker`...),首词在名单里才放行。结果自己用第一天就翻车:

```
⚠️ 不像命令,已拦截(首词不在命令白名单: pwd)。
```

`pwd` 都被拦了!白名单这种"默认拒绝"的逻辑注定跟不上新命令,每遇到一个没收录的就被拦一次,反而成了累赘。

后来我重写成了**黑名单**:默认全部放行,只拦真正危险的操作。规则很简单:

| 判定 | 例子 |
|---|---|
| ✅ 默认放行 | `pwd`、`my-custom-tool`、任意像命令的文本 |
| ✅ 含 sudo 也放行 | `sudo apt install nginx` |
| ❌ 破坏性命令 | `rm -rf /`、`dd ... of=/dev/...`、`mkfs.*`、fork 炸弹 |
| ❌ 密码/密钥 | `password=`、`ghp_xxx`、`sk-xxx`、PEM 私钥 |
| ❌ 高熵长串 | 32+ 字符无空格(疑似 token) |

误复制 token 比误拦命令危险得多,所以密码/密钥这一类依然硬拦。识别规则写了 52 个单元测试覆盖,误伤/漏拦欢迎开 Issue 调整。

**这是我从这次开发里学到的最重要的一课:产品逻辑上,默认信任 > 默认怀疑。** 白名单的"安全"是表面的,黑名单的"放行"才是用户真正想要的。

## 🔧 技术实现里几个值得一提的点

### skhd 由 launchd 启动,PATH 极简

这是开发中踩得最久的一个坑。配置好快捷键后第一次测试——没反应。

排查发现 skhd 日志里全是:

```
zsh: command not found: clipcmd
```

skhd 是 launchd 启动的后台服务,它的 PATH 只有 `/usr/bin:/bin` 这种系统级路径,根本没有用户的 `~/.local/bin` 或 `/opt/homebrew/bin`。所以 skhd 捕获了快捷键、也尝试执行 `clipcmd`,但根本找不到命令。

修复方法:**skhd 配置里必须用 clipcmd 的绝对路径**。我把这条固化进了 `setup-skhd.sh`,开源用户不会踩同样的坑。

> 这是 macOS launchd 服务的通病,任何被 launchd 启动的守护进程都继承极简环境。写配置时永远假设 PATH 是空的。

### 多终端适配:每个终端的脚本模型都不一样

支持 7 个终端,每个的实现方式都不同:

| 终端 | 方式 | 备注 |
|---|---|---|
| **Terminal.app** | `do script`(AppleScript) | 系统自带,默认终端 |
| **iTerm2** | `create tab` + `write text` | 没有原生 `do script` |
| **Ghostty** | `open -na --args -e` | AppleScript 字典实现不完整,只能开新窗口 |
| **Otty** | `otty-cli` 远控 | 无 AppleScript,用专属 CLI |
| **Warp** | keystroke 注入 | 无 AppleScript 字典,需辅助功能权限 |
| **kitty / Alacritty** | `Process` 启动 | 不可 AppleScript,每次开新窗口 |

每个终端都有自己的脾气:有的有完整 AppleScript 字典、有的只有专属 CLI、有的干脆什么都得靠键盘注入。统一封装在一个 `TerminalLauncher.swift` 里,对外只暴露 `run(command:in:mode:)`。`auto` 模式按优先级自动挑已装的终端,默认用 Terminal.app(系统自带、最稳),用户不用关心底下是哪个。

## 📐 项目结构

核心库和 CLI 分层,为以后做菜单栏 App 留好扩展:

```
clipcmd/
├── Sources/
│   ├── ClipCmdCore/        # 共享核心库
│   │   ├── TerminalLauncher.swift   # 多终端派发
│   │   ├── CommandDetector.swift    # 黑名单识别
│   │   ├── ClipboardMonitor.swift   # 剪贴板轮询
│   │   └── TerminalDetector.swift   # 检测已装终端
│   └── clipcmd/            # CLI 入口(ArgumentParser)
├── Tests/                  # 52 个单元测试
├── Formula/                # Homebrew Formula
└── .github/workflows/      # CI + 自动发版
```

菜单栏 App(常驻监听 + 点菜单执行)以后可以直接 `import ClipCmdCore`,核心逻辑零改动。这也是当初分层的价值——核心只写一遍,触发方式随便换。

## 📥 获取与体验

项目已开源,欢迎大家试用、提 Issue、贡献代码。

- **GitHub**: <https://github.com/GGGWB/clipcmd>
- **安装**: `brew tap GGGWB/clipcmd https://github.com/GGGWB/clipcmd && brew install clipcmd`
- **详细文档**: README 里有完整的「快速上手」和「完整教程」两段式文档

如果你也在用 AI 编程工具,被「复制 → 切终端 → 粘贴 → 回车」烦过,试试看。欢迎反馈使用体验,也欢迎 PR 加新终端支持、调整识别规则。

---

**License**: MIT,随便用。
