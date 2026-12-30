# SPDX-License-Identifier: GPL-3.0-or-later
"""Scene properties and Add-on Preferences (with interactive keymap editor) for SketchUp Groups."""

import bpy
import rna_keymap_ui
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    StringProperty,
)
from bpy.types import AddonPreferences

from . import keymaps
from .i18n import tr



_syncing_origin_mode = False


def _on_pref_origin_mode_update(self, context):
    global _syncing_origin_mode
    if _syncing_origin_mode:
        return
    _syncing_origin_mode = True
    try:
        if context and context.scene and hasattr(context.scene, "su_origin_mode"):
            context.scene.su_origin_mode = self.default_origin_mode
    finally:
        _syncing_origin_mode = False


def _on_scene_origin_mode_update(self, context):
    global _syncing_origin_mode
    if _syncing_origin_mode:
        return
    _syncing_origin_mode = True
    try:
        prefs = context.preferences.addons[__package__].preferences
        if prefs and prefs.default_origin_mode != self.su_origin_mode:
            prefs.default_origin_mode = self.su_origin_mode
    except Exception:
        pass
    finally:
        _syncing_origin_mode = False



def _on_empty_display_update(self, context):
    from . import utils
    if context and context.scene:
        for obj in context.scene.objects:
            if utils.is_group(obj):
                utils.update_group_empty_size(obj)


def _on_isolation_mode_update(self, context):
    from . import utils
    if context and context.scene:
        utils.apply_isolation_state(context.scene)


class SUGroupAddonPreferences(AddonPreferences):
    bl_idname = __package__

    language: EnumProperty(
        name="Language / 语言",
        description="Interface language for the SketchUp Groups add-on",
        items=[
            ('AUTO', "Auto (自动)", "Follow Blender locale (default Chinese)"),
            ('ZH', "简体中文", "Simplified Chinese interface"),
            ('EN', "English", "English interface"),
        ],
        default='AUTO',
    )

    default_origin_mode: EnumProperty(
        name="Default Group Origin / 默认组原点",
        description="Where to place the group origin when creating a new group or component",
        items=[
            ('MIN_CORNER', "Bottom-Front-Left (SketchUp默认角点)", "Bounding box minimum corner (SketchUp default)"),
            ('BOTTOM_CENTER', "Bottom Center (底面中心)", "Bottom center of the bounding box"),
            ('CENTER', "Bounding Box Center (几何中心)", "Center of the bounding box"),
            ('ACTIVE', "Active Object (活动物体原点)", "Use the active object's location"),
            ('CURSOR', "3D Cursor (3D游标)", "Use the 3D cursor location"),
        ],
        default='MIN_CORNER',
        update=_on_pref_origin_mode_update,
    )

    # Header UI visibility toggles
    show_view3d_header_buttons: BoolProperty(
        name="3D 视口上方页眉显示快捷按钮 (Show Buttons in 3D View Header)",
        description="在 3D 视口顶部页眉栏显示建组、组件、进出组等快捷按钮与下拉面板",
        default=True,
    )

    show_topbar_menu: BoolProperty(
        name="Blender 顶部菜单栏显示「SU打组」入口 (Show Menu in Topbar)",
        description="在 Blender 最上方主菜单栏（文件/编辑/渲染旁）显示 SU打组 菜单",
        default=True,
    )

    enable_double_click: BoolProperty(
        name="Double-Click to Enter/Exit Group (双击进出组)",
        description="Double-click a group in 3D View to enter it, or double-click empty space to exit",
        default=True,
    )

    auto_sync_components_on_exit: BoolProperty(
        name="Auto-Sync Instances on Exit (退出实例组时自动同步)",
        description="Automatically synchronize child hierarchy and transforms across all component instances when exiting",
        default=True,
    )

    auto_update_group_origin: BoolProperty(
        name="组内编辑时动态更新组原点 (Dynamic Group Origin)",
        description="进入组内移动、缩放或增删模型时，自动重新计算并更新组原点位置",
        default=True,
    )

    auto_parent_new_objects: BoolProperty(
        name="Auto-Parent New Objects Inside Open Group (组内新建物体自动归组)",
        description="Automatically parent newly created objects into the currently open group",
        default=True,
    )

    auto_purge_empty: BoolProperty(
        name="Auto-Purge Empty Groups on Exit (退出时自动清理空组)",
        description="Delete group containers that have no remaining children when exiting",
        default=False,
    )

    # Bounding Box Colors
    color_group: FloatVectorProperty(
        name="Group Box Color / 普通组包围盒颜色",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(0.20, 0.58, 1.0, 0.85),
    )

    color_component: FloatVectorProperty(
        name="Instance Group Box Color / 实例组包围盒颜色",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(0.12, 0.85, 0.72, 0.90),
    )

    color_active_edit: FloatVectorProperty(
        name="Editing Group Box Color / 当前编辑组虚线框颜色",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(1.0, 0.76, 0.15, 0.95),
    )

    color_locked: FloatVectorProperty(
        name="Locked Group Box Color / 锁定组包围盒颜色",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
        default=(0.95, 0.22, 0.22, 0.95),
    )

    empty_display_mode: EnumProperty(
        name="组中心十字光标显示 / Group Axis Cross",
        description="控制组空物体中心十字线的显示大小，避免小物体被十字光标遮挡",
        items=[
            ('AUTO', "自适应物体大小 (Auto)", "Scale axis cross proportionally to group bounding box"),
            ('HIDDEN', "隐藏十字线（仅保留原点点）", "Hide cross lines completely (size = 0)"),
            ('FIXED', "固定尺寸 (Fixed)", "Use a fixed display size"),
        ],
        default='AUTO',
        update=_on_empty_display_update,
    )

    empty_auto_ratio: FloatProperty(
        name="自适应十字比例 / Auto Cross Ratio",
        description="自适应模式下，十字光标占组尺寸的比例",
        min=0.0,
        max=0.30,
        default=0.08,
        update=_on_empty_display_update,
    )

    empty_fixed_size: FloatProperty(
        name="固定十字尺寸 / Fixed Cross Size",
        description="固定尺寸模式下的空物体显示大小",
        min=0.0,
        max=1.0,
        default=0.05,
        update=_on_empty_display_update,
    )

    bbox_line_width: FloatProperty(
        name="Box Line Width / 包围盒线宽",
        min=1.0,
        max=5.0,
        default=1.8,
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "language")
        layout.prop(self, "default_origin_mode")

        # Header & UI options
        box_ui = layout.box()
        box_ui.label(text=tr("页眉与界面显示", "Header & UI Placement"), icon='TOPBAR')
        box_ui.prop(self, "show_view3d_header_buttons")
        box_ui.prop(self, "show_topbar_menu")

        # Interaction & Sync
        box = layout.box()
        box.label(text=tr("交互与同步设置", "Interaction & Sync"), icon='SETTINGS')
        box.prop(self, "enable_double_click")
        box.prop(self, "auto_sync_components_on_exit")
        box.prop(self, "auto_update_group_origin")
        box.prop(self, "auto_parent_new_objects")
        box.prop(self, "auto_purge_empty")

        # Bounding Box Colors
        box2 = layout.box()
        box2.label(text=tr("视口包围盒外观", "Viewport Bounding Box Appearance"), icon='SHADING_BBOX')
        col = box2.column(align=True)
        col.prop(self, "color_group")
        col.prop(self, "color_component")
        col.prop(self, "color_active_edit")
        col.prop(self, "color_locked")
        col.prop(self, "bbox_line_width")
        col.separator()
        col.prop(self, "empty_display_mode")
        if self.empty_display_mode == 'AUTO':
            col.prop(self, "empty_auto_ratio")
        elif self.empty_display_mode == 'FIXED':
            col.prop(self, "empty_fixed_size")

        # Interactive Customizable Shortcuts Section
        box3 = layout.box()
        header_row = box3.row(align=True)
        header_row.label(
            text=tr("自定义快捷键（点击按键框即可重新录制）", "Customizable Shortcuts (Click key box to rebind)"),
            icon='KEYINGSET',
        )
        header_row.operator(
            "su_group.reset_keymaps",
            text=tr("恢复默认快捷键", "Reset Defaults"),
            icon='LOOP_BACK',
        )

        wm = context.window_manager
        kc_user = wm.keyconfigs.user
        if kc_user is not None:
            for spec in keymaps.DEFAULT_KEYMAP_SPECS:
                km_name, _space, idname, _kt, _val, _c, _s, _a, props_dict, label_zh, label_en = spec
                km_user, kmi_user = keymaps.find_user_kmi(kc_user, km_name, idname, props_dict)
                if km_user is not None and kmi_user is not None:
                    sub = box3.column()
                    sub.label(text=tr(label_zh, label_en))
                    sub.context_pointer_set("keymap", km_user)
                    rna_keymap_ui.draw_kmi([], kc_user, km_user, kmi_user, sub, 0)
        else:
            box3.label(text=tr("未检测到用户键位配置", "User keyconfig unavailable"), icon='ERROR')


def register_scene_props():
    bpy.types.Scene.su_edit_stack = StringProperty(
        name="Edit Stack JSON",
        description="Internal JSON list of currently open nested group names",
        default="[]",
    )
    bpy.types.Scene.su_saved_states = StringProperty(
        name="Saved Visibility States JSON",
        description="Internal JSON snapshot of object visibility and display types before isolation",
        default="{}",
    )
    bpy.types.Scene.su_auto_select_group = BoolProperty(
        name="自动整组选中",
        description="点击组内任意物体时自动选中整个闭合组（SketchUp 核心交互）",
        default=True,
    )
    bpy.types.Scene.su_isolation_mode = EnumProperty(
        name="外部显示模式",
        description="编辑组时如何显示组外其余模型",
        items=[
            ('NONE', "正常显示", "Keep rest of model normal and visible"),
            ('WIRE_REST', "线框淡化外部", "Display rest of model as non-selectable wireframe"),
            ('HIDE_REST', "隐藏其余模型", "Hide rest of model while editing group (SketchUp Hide Rest of Model)"),
        ],
        default='WIRE_REST',
        update=_on_isolation_mode_update,
    )
    bpy.types.Scene.su_hide_similar_components = BoolProperty(
        name="隐藏相似实例组",
        description="编辑实例组时隐藏其他同类实例组",
        default=False,
        update=_on_isolation_mode_update,
    )
    bpy.types.Scene.su_show_bbox = BoolProperty(
        name="显示组包围盒",
        description="在3D视口绘制 SketchUp 风格组包围盒与编辑虚线框",
        default=True,
    )
    bpy.types.Scene.su_show_hud = BoolProperty(
        name="显示层级面包屑 HUD",
        description="进入组编辑时在3D视口左上角显示当前嵌套路径提示",
        default=True,
    )
    bpy.types.Scene.su_origin_mode = EnumProperty(
        name="组原点位置",
        description="创建组或重设组原点时的对齐位置",
        items=[
            ('MIN_CORNER', "左下前角 (SU默认)", "Bounding box minimum corner"),
            ('BOTTOM_CENTER', "底面中心", "Bounding box bottom center"),
            ('CENTER', "几何中心", "Bounding box center"),
            ('ACTIVE', "活动物体", "Active object origin"),
            ('CURSOR', "3D 游标", "3D Cursor location"),
        ],
        default='MIN_CORNER',
        update=_on_scene_origin_mode_update,
    )


def unregister_scene_props():
    props = (
        "su_edit_stack",
        "su_saved_states",
        "su_auto_select_group",
        "su_isolation_mode",
        "su_hide_similar_components",
        "su_show_bbox",
        "su_show_hud",
        "su_origin_mode",
    )
    for prop in props:
        if hasattr(bpy.types.Scene, prop):
            delattr(bpy.types.Scene, prop)


def register():
    bpy.utils.register_class(SUGroupAddonPreferences)
    register_scene_props()


def unregister():
    unregister_scene_props()
    bpy.utils.unregister_class(SUGroupAddonPreferences)
