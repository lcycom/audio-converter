# Electron 方案设计文档

> 本文档为设计说明，Electron 版本未在本仓库实现（需独立项目）。

## 架构

```
audio-converter-electron/
├── main.js              # Electron 主进程
├── preload.js           # 预加载脚本
├── renderer/
│   ├── index.html       # 界面
│   ├── style.css        # 样式
│   └── app.js           # 渲染进程逻辑
├── backend/             # Python 后端（Flask/FastAPI）
│   ├── server.py
│   └── core/            # 复用 Python 核心模块
└── package.json
```

## 优缺点

**优点**：
- 界面最精美（HTML/CSS/JS 全生态）
- 可复用 Web 前端技能
- 社区资源丰富

**缺点**：
- 体积大（~150MB+，含 Chromium）
- 内存占用高（双进程）
- 非严格单 exe（electron-builder 生成安装包）

## 实现思路

1. Python 后端用 FastAPI 提供 REST API（转换/解密）
2. Electron 主进程启动 Python 子进程
3. 渲染进程通过 HTTP 调用后端 API
4. electron-builder 打包

## 适用场景

- 需要极致界面美观度
- 团队有前端技术栈
- 不在意体积
