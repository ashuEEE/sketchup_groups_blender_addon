# SketchUp Groups for Blender

将 SketchUp 的「打组 / 组件」工作流完整移植到 Blender 的插件。单选整组、双击进出多层嵌套组、隔离 / 隐藏其余模型、关联组件自动同步、设为唯一、锁定红框、炸开、重设原点、顶部页眉快捷栏及可自定义快捷键。

兼容 **Blender 3.6 LTS ~ 4.5+**，支持 OpenGL / Metal / Vulkan 渲染后端，无已废弃的 `bgl` 依赖。

## 安装

1. 在 [Releases](../../releases/latest) 页面下载最新版安装包 `sketchup_groups_blender_addon_v1.2.12.zip`。
2. 打开 Blender，进入 **编辑 (Edit) → 偏好设置 (Preferences) → 插件 (Add-ons)**。
3. 点击右上角 **从磁盘安装 (Install from Disk...)**（Blender 4.2+ 在右上角下拉箭头中），选择下载的 zip 并安装。
4. 勾选启用 **Object: SketchUp Groups (完整打组与实例系统)**。

也可以从源码自行打包：

```bash
python build_addon.py
```

生成的 `sketchup_groups_blender_addon.zip` 可直接用于 Blender「从磁盘安装」。

## 界面入口

- **Blender 顶部主菜单栏**：在窗口最上方菜单栏（文件 / 编辑 / 渲染旁）新增 **SU打组** 下拉菜单。
- **3D 视口上方页眉栏**：提供 **SU打组** 快捷下拉面板及一键按钮（创建组、创建组件、进入 / 退出组、炸开、锁定）。
- **右侧 N 面板**：按 `N` 打开侧边栏，切换到 **SU打组** 标签页。
- **右键菜单 & 饼菜单**：3D 视口右键 → **SketchUp 打组**，或按 `Ctrl + Shift + G` 呼出饼菜单。

## 组中心十字光标

创建组或在组内缩放 / 调整物体时，组空物体（Empty）的十字线会按组包围盒最大尺寸的比例自动缩放（默认 8%，最小缩至 0.2mm），小物体不会再被巨型十字遮挡。

可在 **偏好设置 → 插件 → SketchUp Groups → 视口包围盒外观** 中调整：

- **组中心十字光标显示**：`自适应物体大小 (Auto)` / `隐藏十字线（仅保留原点点）` / `固定尺寸 (Fixed)`。
- **自适应十字比例**：Auto 模式下十字光标占组尺寸的比例（默认 `0.08`，范围 `0 ~ 0.30`）。
- **固定十字尺寸**：Fixed 模式下的空物体显示大小（默认 `0.05`）。

修改后立即同步到当前场景中的所有组。

## 自定义快捷键

1. 点击顶部页眉 **SU打组 → 自定义快捷键设置...**（或在 **偏好设置 → 插件 → 展开 SketchUp Groups**）。
2. 在 **自定义快捷键** 区域中，点击任意功能的按键框并直接按下新组合键即可完成重新绑定，也可勾选 / 取消勾选单独启用或禁用某项快捷键。
3. 点击右上角 **恢复默认快捷键** 可随时一键还原；修改后在 Blender 偏好设置左下角保存用户设置即可永久生效。

## 默认快捷键一览

| 快捷键 | 功能 |
| :--- | :--- |
| `Ctrl + G` | 创建组 (Make Group) |
| `Ctrl + Shift + G` | 呼出 SketchUp 打组饼菜单 |
| `左键双击组` / `Enter` | 进入组编辑 |
| `ESC` / `双击空白处` | 退出当前组 |
| `Shift + ESC` | 一键退出到场景根层级 |
| `Shift + D` | 复制整组及组内模型并跟随鼠标移动（独立副本） |
| `Alt + D` | 实例复制整组并跟随鼠标移动（关联同步） |
| `Delete` / `X` | 删除整组及组内全部子物体（未选中组时保持原生删除） |
| `H` / `Shift + H` | 隐藏整组及内部子物体 / 隐藏未选中物体（`Alt + H` 全部取消隐藏） |
| `Ctrl + Alt + E` | 炸开组 (Explode) |
| `Ctrl + Alt + L` | 锁定 / 解锁组 (Lock / Unlock) |
| `Ctrl + Alt + U` | 设为唯一 (Make Unique) |
| `Ctrl + Alt + H` | 切换隐藏其余模型 (Hide Rest of Model) |

## 目录结构

```
sketchup_groups/        # Blender 插件主包
├── __init__.py         # bl_info 与注册入口
├── handlers.py         # 依赖图事件处理
├── i18n.py             # 本地化工具
├── keymaps.py          # 快捷键注册表
├── operators.py        # 核心操作符
├── overlay.py          # 视口 GPU 边框与面包屑 HUD
├── properties.py       # 场景属性与插件偏好设置
├── ui.py               # 菜单、页眉、N 面板与饼菜单
└── utils.py            # 层级数据模型与几何计算
build_addon.py          # 打包为 Blender 可安装的 zip
```

## 更新日志

### v1.2.12

- 修复小物体打组后中心十字光标过大的问题，改为按组包围盒尺寸自动适配（最大尺寸的 8%，最低 0.2mm）。
- 偏好设置 → 插件 → SketchUp Groups → 视口包围盒外观 新增「组中心十字光标显示」选项：自适应 / 隐藏十字线（仅保留原点点） / 固定尺寸，并可调整自适应比例；修改后立即同步到场景中的所有组。
- 创建组以及在组内缩放 / 调整物体时自动更新十字光标尺寸。

### v1.2.11

- 首个公开版本：SketchUp 式打组与组件工作流、可自定义快捷键。

## 许可证

[GPL-3.0-or-later](LICENSE) — 源码文件均带有 `SPDX-License-Identifier: GPL-3.0-or-later` 声明。
