# SPDX-License-Identifier: GPL-3.0-or-later
"""N-Panel UI, Top Header Toolbar & Popover, Topbar Menu, Right-Click Menu, and Pie Menu."""

import bpy
from bpy.types import Menu, Panel

from . import utils
from .i18n import tr


# ---------------------------------------------------------------------------
# N-Panel Sidebar ("SU打组")
# ---------------------------------------------------------------------------

class SU_PT_main_panel(Panel):
    bl_label = "SketchUp 打组 (SU Groups)"
    bl_idname = "SU_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SU打组"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        stack = utils.get_edit_stack(scene)

        # Current Hierarchy Status Box
        status_box = layout.box()
        if stack:
            row = status_box.row(align=True)
            row.label(text=tr("正在编辑组：", "Editing Group:"), icon='OUTLINER_OB_EMPTY')
            path_str = " › ".join(g.name for g in stack)
            status_box.label(text=path_str)

            row_exit = status_box.row(align=True)
            row_exit.scale_y = 1.25
            op_up = row_exit.operator("su_group.exit_group", text=tr("退出当前组", "Exit Group"), icon='LOOP_BACK')
            op_up.to_root = False
            if len(stack) > 1:
                op_root = row_exit.operator("su_group.exit_group", text=tr("退回根层级", "To Root"), icon='HOME')
                op_root.to_root = True
        else:
            status_box.label(text=tr("当前层级：场景根层级", "Level: Scene Root"), icon='SCENE_DATA')

        # Core Create / Enter / Explode / Lock
        col = layout.column(align=True)
        row1 = col.row(align=True)
        row1.scale_y = 1.3
        row1.operator("su_group.make_group", text=tr("创建组 (Ctrl+G)", "Make Group (Ctrl+G)"), icon='GROUP')

        row2 = col.row(align=True)
        row2.scale_y = 1.2
        row2.operator("su_group.enter_group", text=tr("进入组", "Enter Group"), icon='FULLSCREEN_ENTER')
        row2.operator("su_group.duplicate_group", text=tr("智能复制", "Duplicate"), icon='DUPLICATE')

        row3 = col.row(align=True)
        op_exp = row3.operator("su_group.explode_group", text=tr("炸开组", "Explode"), icon='MOD_EXPLODE')
        op_exp.recursive = False
        op_exp_all = row3.operator("su_group.explode_group", text=tr("彻底炸开", "Explode All"), icon='TRASH')
        op_exp_all.recursive = True

        col.operator("su_group.toggle_lock", text=tr("锁定 / 解锁组", "Lock / Unlock"), icon='LOCKED')


class SU_PT_component_panel(Panel):
    bl_label = "实例组工具 (Instances)"
    bl_idname = "SU_PT_component_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SU打组"
    bl_parent_id = "SU_PT_main_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        col = layout.column(align=True)
        col.operator("su_group.make_unique", text=tr("设为唯一 (断开关联)", "Make Unique"), icon='UNLINKED')
        col.operator("su_group.sync_component", text=tr("立即同步同类实例", "Sync Instances"), icon='FILE_REFRESH')
        col.operator("su_group.select_instances", text=tr("全选同类实例组", "Select All Instances"), icon='RESTRICT_SELECT_OFF')

        op_to_grp = layout.operator("su_group.convert_type", text=tr("转为独立普通组", "Convert to Standalone Group"), icon='GROUP')
        op_to_grp.target_type = 'GROUP'


class SU_PT_tools_panel(Panel):
    bl_label = "成员、原点与清理"
    bl_idname = "SU_PT_tools_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SU打组"
    bl_parent_id = "SU_PT_main_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        box1 = layout.box()
        box1.label(text=tr("组成员调整", "Membership"), icon='OUTLINER')
        row = box1.row(align=True)
        row.operator("su_group.add_to_group", text=tr("加入活动组", "Add to Group"), icon='ADD')
        row.operator("su_group.remove_from_group", text=tr("移出当前组", "Remove"), icon='REMOVE')

        box2 = layout.box()
        box2.label(text=tr("组坐标轴原点", "Group Origin"), icon='OBJECT_ORIGIN')
        box2.prop(scene, "su_origin_mode", text="")
        op_orig = box2.operator("su_group.reset_origin", text=tr("重设选中组原点", "Reset Selected Origin"), icon='PIVOT_ACTIVE')
        op_orig.origin_mode = utils.get_effective_origin_mode(scene)

        box3 = layout.box()
        box3.label(text=tr("场景清理", "Cleanup"), icon='BRUSH_DATA')
        box3.operator("su_group.purge_empty", text=tr("清理所有空组", "Purge Empty Groups"), icon='BRUSH_DATA')


class SU_PT_display_panel(Panel):
    bl_label = "隔离显示与快捷键"
    bl_idname = "SU_PT_display_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SU打组"
    bl_parent_id = "SU_PT_main_panel"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        layout.prop(scene, "su_auto_select_group", text=tr("自动整组选中 (SU模式)", "Auto-Select Whole Group"))
        layout.prop(scene, "su_isolation_mode", text=tr("组外显示", "Rest of Model"))
        layout.prop(scene, "su_hide_similar_components", text=tr("隐藏相似实例组", "Hide Similar Instances"))

        row = layout.row(align=True)
        row.prop(scene, "su_show_bbox", text=tr("包围盒", "BBox"), toggle=True, icon='SHADING_BBOX')
        row.prop(scene, "su_show_hud", text=tr("层级HUD", "HUD"), toggle=True, icon='INFO')

        layout.separator()
        layout.operator(
            "su_group.open_preferences",
            text=tr("自定义快捷键 / 插件设置", "Customize Shortcuts / Prefs"),
            icon='KEYINGSET',
        )


class SU_PT_outliner_panel(Panel):
    bl_label = "场景组大纲 (Group List)"
    bl_idname = "SU_PT_outliner_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "SU打组"
    bl_parent_id = "SU_PT_main_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        groups = utils.get_all_groups_in_scene(scene)

        if not groups:
            layout.label(text=tr("当前场景暂无组", "No groups in scene"), icon='INFO')
            return

        groups.sort(key=lambda g: (len(utils.get_ancestor_groups(g)), g.name))

        col = layout.column(align=True)
        for grp in groups[:40]:
            depth = len(utils.get_ancestor_groups(grp))
            indent = "  " * depth
            is_comp = utils.is_component(grp)
            locked = utils.is_locked(grp)

            row = col.row(align=True)
            icon = 'LOCKED' if locked else ('LINKED' if is_comp else 'GROUP')

            op_sel = row.operator(
                "su_group.select_from_list",
                text=f"{indent}{grp.name}",
                icon=icon,
                emboss=False,
            )
            op_sel.group_name = grp.name
            op_sel.enter_immediately = False

            op_ent = row.operator(
                "su_group.select_from_list",
                text="",
                icon='FULLSCREEN_ENTER',
            )
            op_ent.group_name = grp.name
            op_ent.enter_immediately = True


# ---------------------------------------------------------------------------
# 3D Viewport Top Header Popover & Quick Action Buttons
# ---------------------------------------------------------------------------

class SU_PT_header_popover(Panel):
    bl_label = "SketchUp 打组工具"
    bl_idname = "SU_PT_header_popover"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 13

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        stack = utils.get_edit_stack(scene)

        if stack:
            box = layout.box()
            box.label(text=" › ".join(g.name for g in stack), icon='OUTLINER_OB_EMPTY')
            row = box.row(align=True)
            op_up = row.operator("su_group.exit_group", text=tr("退出当前组", "Exit Group"), icon='LOOP_BACK')
            op_up.to_root = False
            if len(stack) > 1:
                op_root = row.operator("su_group.exit_group", text=tr("退回根层级", "To Root"), icon='HOME')
                op_root.to_root = True

        col = layout.column(align=True)
        col.label(text=tr("打组操作", "Group Actions"), icon='GROUP')
        row1 = col.row(align=True)
        row1.operator("su_group.make_group", text=tr("创建组", "Make Group"), icon='GROUP')
        row1.operator("su_group.enter_group", text=tr("进入组", "Enter"), icon='FULLSCREEN_ENTER')

        row2 = col.row(align=True)
        op_exp = row2.operator("su_group.explode_group", text=tr("炸开组", "Explode"), icon='MOD_EXPLODE')
        op_exp.recursive = False
        row2.operator("su_group.toggle_lock", text=tr("锁定/解锁", "Lock"), icon='LOCKED')

        row3 = col.row(align=True)
        row3.operator("su_group.make_unique", text=tr("设为唯一", "Unique"), icon='UNLINKED')
        row3.operator("su_group.sync_component", text=tr("同步实例", "Sync"), icon='FILE_REFRESH')

        row4 = col.row(align=True)
        op_d1 = row4.operator("su_group.duplicate_move", text=tr("复制 (Shift+D)", "Duplicate"), icon='DUPLICATE')
        op_d1.linked = False
        op_d2 = row4.operator("su_group.duplicate_move", text=tr("实例 (Alt+D)", "Instance"), icon='LINKED')
        op_d2.linked = True

        layout.separator()
        col2 = layout.column(align=True)
        col2.label(text=tr("组成员调整", "Group Membership"), icon='OUTLINER')
        r_mem = col2.row(align=True)
        r_mem.operator("su_group.add_to_group", text=tr("加入组", "Add"), icon='ADD')
        r_mem.operator("su_group.remove_from_group", text=tr("移出组", "Remove"), icon='REMOVE')

        layout.separator()
        layout.prop(scene, "su_origin_mode", text=tr("组原点", "Origin"))
        layout.prop(scene, "su_auto_select_group", text=tr("自动整组选中", "Auto-Select Group"))
        layout.prop(scene, "su_isolation_mode", text=tr("组外显示", "Rest"))
        layout.prop(scene, "su_hide_similar_components", text=tr("隐藏相似实例组", "Hide Similar"))

        r_vis = layout.row(align=True)
        r_vis.prop(scene, "su_show_bbox", text=tr("包围盒", "BBox"), toggle=True, icon='SHADING_BBOX')
        r_vis.prop(scene, "su_show_hud", text=tr("HUD", "HUD"), toggle=True, icon='INFO')

        layout.separator()
        layout.operator(
            "su_group.open_preferences",
            text=tr("自定义快捷键设置...", "Customize Shortcuts..."),
            icon='KEYINGSET',
        )


def _draw_view3d_header(self, context):
    """Draw compact SketchUp Group toolbar buttons in the 3D Viewport top header."""
    prefs = utils.get_prefs()
    if prefs and not prefs.show_view3d_header_buttons:
        return

    layout = self.layout
    scene = context.scene
    stack = utils.get_edit_stack(scene)

    row = layout.row(align=True)
    row.separator(factor=0.5)

    # Popover dropdown button with clear label
    row.popover(
        panel=SU_PT_header_popover.bl_idname,
        text=tr("SU打组", "SU Groups"),
        icon='GROUP',
    )

    if context.mode == 'OBJECT':
        # Direct quick-click icon buttons right on the header
        row.operator("su_group.make_group", text="", icon='ADD')
        row.operator("su_group.enter_group", text="", icon='FULLSCREEN_ENTER')

        if stack:
            op_exit = row.operator(
                "su_group.exit_group",
                text=tr(f"退出:{stack[-1].name}", f"Exit:{stack[-1].name}"),
                icon='LOOP_BACK',
            )
            op_exit.to_root = False
        else:
            op_exp = row.operator("su_group.explode_group", text="", icon='MOD_EXPLODE')
            op_exp.recursive = False

        row.operator("su_group.toggle_lock", text="", icon='LOCKED')


# ---------------------------------------------------------------------------
# Blender Main Topbar Menu (next to File / Edit / Render / Window / Help)
# ---------------------------------------------------------------------------

def _draw_topbar_menu(self, context):
    prefs = utils.get_prefs()
    if prefs and not prefs.show_topbar_menu:
        return
    self.layout.menu(SU_MT_context_submenu.bl_idname, text=tr("SU打组", "SU Groups"))


# ---------------------------------------------------------------------------
# Pie Menu (Ctrl + Shift + G)
# ---------------------------------------------------------------------------

class SU_MT_pie_menu(Menu):
    bl_label = "SketchUp 打组菜单"
    bl_idname = "SU_MT_pie_menu"

    def draw(self, context):
        pie = self.layout.menu_pie()
        scene = context.scene
        in_group = bool(utils.get_edit_stack(scene))

        # West
        pie.operator("su_group.make_group", text=tr("创建组", "Make Group"), icon='GROUP')
        # East
        op_inst_pie = pie.operator("su_group.duplicate_move", text=tr("实例复制 (Alt+D)", "Instance (Alt+D)"), icon='LINKED')
        op_inst_pie.linked = True
        # South
        if in_group:
            op_exit = pie.operator("su_group.exit_group", text=tr("退出当前组", "Exit Group"), icon='LOOP_BACK')
            op_exit.to_root = False
        else:
            pie.operator("su_group.explode_group", text=tr("炸开组", "Explode"), icon='MOD_EXPLODE')
        # North
        pie.operator("su_group.enter_group", text=tr("进入组", "Enter Group"), icon='FULLSCREEN_ENTER')
        # North-West
        pie.operator("su_group.toggle_lock", text=tr("锁定 / 解锁", "Lock / Unlock"), icon='LOCKED')
        # North-East
        pie.operator("su_group.make_unique", text=tr("设为唯一", "Make Unique"), icon='UNLINKED')
        # South-West
        op_hide_pie = pie.operator("su_group.hide_group", text=tr("隐藏整组 (H)", "Hide Group (H)"), icon='HIDE_ON')
        op_hide_pie.unselected = False
        # South-East
        op_dup_pie = pie.operator("su_group.duplicate_move", text=tr("复制整组 (Shift+D)", "Duplicate (Shift+D)"), icon='DUPLICATE')
        op_dup_pie.linked = False


# ---------------------------------------------------------------------------
# 3D View Right-Click Context Menu & Topbar Submenu
# ---------------------------------------------------------------------------

class SU_MT_context_submenu(Menu):
    bl_label = "SketchUp 打组 (SU Groups)"
    bl_idname = "SU_MT_context_submenu"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        in_group = bool(utils.get_edit_stack(scene))

        layout.operator("su_group.make_group", text=tr("创建组 (Make Group)", "Make Group"), icon='GROUP')
        layout.separator()

        layout.operator("su_group.enter_group", text=tr("进入组 (Edit Group)", "Edit Group"), icon='FULLSCREEN_ENTER')
        if in_group:
            op_up = layout.operator("su_group.exit_group", text=tr("退出组 (Close Group)", "Close Group"), icon='LOOP_BACK')
            op_up.to_root = False
            op_root = layout.operator("su_group.exit_group", text=tr("退出到根层级", "Exit to Root"), icon='HOME')
            op_root.to_root = True
        layout.separator()

        op_exp = layout.operator("su_group.explode_group", text=tr("炸开 (Explode)", "Explode"), icon='MOD_EXPLODE')
        op_exp.recursive = False
        layout.operator("su_group.toggle_lock", text=tr("锁定 / 解锁 (Lock / Unlock)", "Lock / Unlock"), icon='LOCKED')
        layout.operator("su_group.make_unique", text=tr("设为唯一 (Make Unique)", "Make Unique"), icon='UNLINKED')
        op_dup = layout.operator("su_group.duplicate_move", text=tr("复制整组并移动 (Shift+D)", "Duplicate Group (Shift+D)"), icon='DUPLICATE')
        op_dup.linked = False
        op_inst = layout.operator("su_group.duplicate_move", text=tr("实例复制整组 (Alt+D)", "Duplicate Linked (Alt+D)"), icon='LINKED')
        op_inst.linked = True
        op_hide = layout.operator("su_group.hide_group", text=tr("隐藏整组及子物体 (H)", "Hide Group & Contents (H)"), icon='HIDE_ON')
        op_hide.unselected = False
        op_del = layout.operator("su_group.delete_group", text=tr("删除整组及子物体 (X/Del)", "Delete Group & Contents"), icon='TRASH')
        op_del.confirm = False
        layout.separator()

        layout.operator("su_group.add_to_group", text=tr("添加到活动组", "Add to Active Group"), icon='ADD')
        layout.operator("su_group.remove_from_group", text=tr("从组中移出", "Remove from Group"), icon='REMOVE')
        layout.separator()

        layout.operator("su_group.toggle_hide_rest", text=tr("切换隐藏其余模型", "Toggle Hide Rest of Model"), icon='HIDE_OFF')
        layout.separator()

        layout.operator("su_group.open_preferences", text=tr("自定义快捷键 / 插件设置", "Customize Shortcuts / Prefs"), icon='KEYINGSET')


def _draw_object_context_menu(self, context):
    layout = self.layout
    layout.separator()
    layout.menu(SU_MT_context_submenu.bl_idname, text=tr("SketchUp 打组", "SketchUp Groups"), icon='GROUP')


CLASSES = (
    SU_PT_main_panel,
    SU_PT_component_panel,
    SU_PT_tools_panel,
    SU_PT_display_panel,
    SU_PT_outliner_panel,
    SU_PT_header_popover,
    SU_MT_pie_menu,
    SU_MT_context_submenu,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_MT_object_context_menu.append(_draw_object_context_menu)
    bpy.types.VIEW3D_HT_header.append(_draw_view3d_header)
    bpy.types.TOPBAR_MT_editor_menus.append(_draw_topbar_menu)


def unregister():
    bpy.types.TOPBAR_MT_editor_menus.remove(_draw_topbar_menu)
    bpy.types.VIEW3D_HT_header.remove(_draw_view3d_header)
    bpy.types.VIEW3D_MT_object_context_menu.remove(_draw_object_context_menu)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
