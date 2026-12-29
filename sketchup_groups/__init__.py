# SPDX-License-Identifier: GPL-3.0-or-later
"""
SketchUp Groups for Blender — Full SketchUp-style Grouping & Component Workflow.
Compatible with Blender 3.6 LTS through Blender 4.5+.
"""

bl_info = {
    "name": "SketchUp Groups (完整打组与实例系统)",
    "author": "ashu",
    "version": (1, 2, 11),
    "blender": (3, 6, 0),
    "location": "Topbar & 3D View Header | Sidebar (N) > SU打组 | Right-Click Menu | Customizable Shortcuts",
    "description": (
        "完整移植 SketchUp 打组与组件功能：单选整组、双击进出多层嵌套组、隔离/隐藏其余模型、"
        "关联组件自动同步、设为唯一、锁定红框、炸开、重设原点、顶部页眉快捷栏及可自定义快捷键。"
    ),
    "warning": "",
    "doc_url": "",
    "category": "Object",
}

from . import handlers, keymaps, operators, overlay, properties, ui


def register():
    properties.register()
    operators.register()
    handlers.register()
    overlay.register()
    ui.register()
    keymaps.register_keymaps()


def unregister():
    keymaps.unregister_keymaps()
    ui.unregister()
    overlay.unregister()
    handlers.unregister()
    operators.unregister()
    properties.unregister()


if __name__ == "__main__":
    register()
