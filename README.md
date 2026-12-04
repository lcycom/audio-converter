# 音频转换器 & 加密解密工具

类似「硬柿子音频转换器」的跨平台音频转换工具，支持加密格式解密。

## 功能

- **音频格式转换**：MP3 / FLAC / WAV / OGG / AAC / M4A / WMA / AIFF 互转
- **加密格式解密**：支持 6 大平台所有已知加密格式（见下表）
- **完整元数据**：解密后自动写入标题/艺术家/专辑/年份/音轨号/封面图片到输出文件
- **批量处理**：拖拽导入、批量转换/解密
- **跨平台**：Windows / macOS / Linux

### 支持的加密格式（全平台）

| 平台 | 格式 | 扩展名 | 元数据 |
|------|------|--------|--------|
| 网易云音乐 | NCM | .ncm | ✅ 完整(标题/艺术家/专辑/年份/封面) |
| 酷狗音乐 | KGM/KGMA/VPR | .kgm .kgma .vpr | ⚠ 基本 |
| QQ音乐 | QMC旧版 | .qmc0 .qmc3 .qmc4 .qmc6 .qmc2 | ⚠ 基本 |
| QQ音乐 | QMC FLAC/OGG | .qmcflac .qmcogg | ⚠ 基本 |
| QQ音乐 | MGG系列 | .mgg .mgg1 .mgg0 | ⚠ 基本 |
| QQ音乐 | MFLAC系列 | .mflac .mflac0 .mflac1 .mflac2 | ⚠ 基本 |
| 酷我音乐 | KWM/KWE | .kwm .kwe | ⚠ 基本 |
| 虾米音乐 | XM/XAMI | .xm .xami | ⚠ 基本 |
| 咪咕音乐 | MIGU | .migu .miguflac .migump3 | ⚠ 基本 |

> NCM 元数据最完整（文件内嵌 JSON + 封面图片），其他平台加密文件通常不含元数据。

---

## 三种 GUI 方案对比

| 特性 | PySide6（推荐） | Tkinter | Electron |
|------|----------------|---------|----------|
| 依赖 | `pip install PySide6` | Python 内置 | Node.js + npm |
| 界面美观度 | ★★★★★ 现代精美 | ★★★ 朴素 | ★★★★★ 最精美 |
| 打包体积 | ~60-80MB | ~15-25MB | ~150MB+ |
| 跨平台 | ✅ Win/Mac/Linux | ✅ Win/Mac/Linux | ✅ Win/Mac/Linux |
| 单exe打包 | ✅ PyInstaller | ✅ PyInstaller | ⚠ electron-builder |
| 开发效率 | 高（Qt生态） | 中（控件少） | 高（Web技术） |
| 维护成本 | 低 | 低 | 中（双进程） |

- **PySide6**：本项目主推，`gui/pyside6_main.py`，功能最完整
- **Tkinter**：轻量替代，`gui/tkinter_main.py`，无需额外依赖
- **Electron**：设计文档见 `docs/electron_design.md`（前端技术栈，未在本仓库实现）

## 三种解密功能方案

| 方案 | 说明 | 法律风险 |
|------|------|---------|
| **A. 全部实现 + 免责声明**（推荐） | 实现 NCM/KGM/QMC 公开算法，界面显著标注免责声明 | 用户自担 |
| **B. 仅音频转换** | 只做标准格式互转，不涉及任何加密格式 | 零风险 |
| **C. 插件式解密** | 解密功能为可加载插件，用户自行决定启用 | 用户自担 |

- 方案 A：默认启用，见 `core/decryptor_*.py`
- 方案 B：在 GUI 中取消所有解密器勾选即可
- 方案 C：通过 `decryptor_manager.register_decryptor()` 注册自定义插件

> **法律声明**：解密功能仅限处理您本人合法获取的音频文件，用于个人备份/格式转换。
> 请勿用于破解他人版权内容或非法分发。使用者需自行承担相关法律责任。

---

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行

```bash
python main.py                    # 自动选择 GUI（优先 PySide6）
python main.py --gui pyside6      # 强制 PySide6
python main.py --gui tkinter      # 强制 Tkinter
python main.py --cli input.ncm -f mp3   # 命令行模式
```

### FFmpeg

转换功能依赖 FFmpeg。请确保以下任一条件：
1. 系统已安装 FFmpeg 并在 PATH 中
2. 将 FFmpeg 可执行文件放入 `bin/` 目录

---

## 打包

### Windows 单 exe
```bash
python build_windows.py
# 输出: dist/AudioConverter.exe (~60-80MB)
```

### macOS .app
```bash
python build_macos.py
# 输出: dist/AudioConverter.app
```

### Linux 单文件
```bash
python build_linux.py
# 输出: dist/AudioConverter
```

---

## 项目结构

```
audio_converter/
├── main.py                 # 主入口
├── core/                   # 核心模块
│   ├── converter.py        #   音频转换（FFmpeg封装）
│   ├── decryptor_ncm.py    #   NCM解密（网易云）
│   ├── decryptor_kgm.py    #   KGM解密（酷狗）
│   ├── decryptor_qmc.py    #   QMC解密（QQ音乐）
│   └── decryptor_manager.py#   解密管理器（插件注册）
├── gui/                    # GUI界面
│   ├── pyside6_main.py     #   PySide6版本（推荐）
│   └── tkinter_main.py     #   Tkinter版本（轻量）
├── utils/                  # 工具
│   ├── config.py           #   配置管理
│   └── ffmpeg_finder.py    #   FFmpeg查找
├── build_windows.py        # Windows打包
├── build_macos.py          # macOS打包
├── build_linux.py          # Linux打包
└── requirements.txt
```

## 技术说明

解密算法均为公开技术（GitHub 上 unlock-music / ncmdump 等项目有开源实现）：
- **NCM**：AES-128-ECB 解密密钥 + RC4 变种流密码解密音频
- **KGM**：VPR 变种异或加密
- **QMC**：多版本异或/RC4 加密
