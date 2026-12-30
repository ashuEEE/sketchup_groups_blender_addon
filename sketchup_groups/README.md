# SketchUp Groups for Blender（Blender 完整 SketchUp 打组与组件插件 v1.2.12）

兼容 **Blender 3.6 LTS ~ 4.5+**（支持 OpenGL / Metal / Vulkan 渲染后端，无已废弃 `bgl` 依赖）。

## 安装方法

1. 打开 Blender，进入 **编辑 (Edit) → 偏好设置 (Preferences) → 插件 (Add-ons)**。
2. 点击右上角 **从磁盘安装 (Install from Disk...)**（Blender 4.2+ 在右上角下拉箭头中）。
3. 选择下载的 `sketchup_groups_blender_addon.zip` 文件并安装。
4. 勾选启用 **Object: SketchUp Groups (完整打组与组件系统)**。

## 界面入口

- **Blender 顶部主菜单栏**：在窗口最上方菜单栏（文件/编辑/渲染旁）新增 **SU打组** 下拉菜单。
- **3D 视口上方页眉栏**：在 3D 视口页眉处提供 **SU打组** 快捷下拉面板及一键按钮（创建组、创建组件、进入/退出组、炸开、锁定）。
- **右侧 N 面板**：按 `N` 打开侧边栏，切换到 **SU打组** 标签页。
- **右键菜单 & 饼菜单**：3D 视口右键 → **SketchUp 打组**，或按 `Ctrl + Shift + G` 呼出饼菜单。

## 自定义快捷键

1. 点击顶部页眉 **SU打组 → 自定义快捷键设置...**（或在 **偏好设置 → 插件 → 展开 SketchUp Groups**）。
2. 在 **自定义快捷键** 区域中，点击任意功能的按键框并直接按下新组合键即可完成重新绑定，也可勾选/取消勾选单独启用或禁用某项快捷键。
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
