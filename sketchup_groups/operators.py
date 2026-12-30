# SPDX-License-Identifier: GPL-3.0-or-later
"""Operators implementing SketchUp's full grouping and component workflow."""

import json
import uuid
from typing import List, Optional

import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from bpy.types import Operator
from bpy_extras import view3d_utils
from mathutils import Vector

from . import utils
from .i18n import tr


def _ensure_object_mode(context: bpy.types.Context) -> None:
    if context.mode != 'OBJECT':
        try:
            bpy.ops.object.mode_set(mode='OBJECT')
        except Exception:
            pass


def _create_container(
    context: bpy.types.Context,
    selected_objs: List[bpy.types.Object],
    group_type: str,
    name_prefix: str,
    origin_mode: str,
) -> Optional[bpy.types.Object]:
    """Create a SketchUp Group or Component container wrapping selected_objs."""
    scene = context.scene
    active_edit = utils.get_active_edit_group(scene)

    # Filter out objects that are already descendants of another selected object
    selected_set = set(selected_objs)
    top_objs = []
    for obj in selected_objs:
        if obj == active_edit:
            continue
        has_selected_ancestor = False
        curr = obj.parent
        while curr is not None:
            if curr in selected_set:
                has_selected_ancestor = True
                break
            curr = curr.parent
        if not has_selected_ancestor:
            top_objs.append(obj)

    if not top_objs:
        return None

    origin_loc = utils.compute_origin_location(top_objs, origin_mode, context)

    # Create container Empty
    empty_obj = bpy.data.objects.new(name_prefix, None)
    empty_obj.empty_display_type = 'PLAIN_AXES'
    empty_obj.empty_display_size = 0.25
    empty_obj.location = origin_loc
    utils.link_to_same_collections(empty_obj, top_objs, context.collection)

    # Set SketchUp metadata
    empty_obj[utils.PROP_IS_GROUP] = True
    empty_obj[utils.PROP_GROUP_TYPE] = group_type
    empty_obj[utils.PROP_COMP_ID] = str(uuid.uuid4()) if group_type == 'COMPONENT' else ""
    empty_obj[utils.PROP_LOCKED] = False

    # If currently editing inside a parent group, nest this new group inside it
    if active_edit is not None:
        utils.parent_keep_transform(empty_obj, active_edit)

    # Ensure depsgraph has updated matrix_world of empty_obj
    context.view_layer.update()

    # Reparent all selected top-level objects into the new group
    for obj in top_objs:
        utils.parent_keep_transform(obj, empty_obj)

    # Adaptively size the empty cross cursor to fit the group's bounding box
    context.view_layer.update()
    utils.update_group_empty_size(empty_obj)

    # Select only the newly created group container
    bpy.ops.object.select_all(action='DESELECT')
    empty_obj.select_set(True)
    context.view_layer.objects.active = empty_obj

    return empty_obj


# ---------------------------------------------------------------------------
# 1. Make Group / Make Component
# ---------------------------------------------------------------------------

class SU_OT_make_group(Operator):
    bl_idname = "su_group.make_group"
    bl_label = "创建组 (Make Group)"
    bl_description = "将选中物体打包为一个 SketchUp 风格的独立组"
    bl_options = {'REGISTER', 'UNDO'}

    group_name: StringProperty(
        name="组名称",
        default="Group",
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and len(context.selected_objects) > 0

    def execute(self, context):
        selected = [o for o in context.selected_objects if not utils.is_locked(o)]
        if not selected:
            self.report({'WARNING'}, tr("选中物体已锁定或为空，无法创建组", "Selected objects are locked or empty"))
            return {'CANCELLED'}

        origin_mode = utils.get_effective_origin_mode(context.scene)
        grp = _create_container(context, selected, 'GROUP', self.group_name, origin_mode)
        if grp is None:
            self.report({'WARNING'}, tr("未能创建组", "Failed to create group"))
            return {'CANCELLED'}

        self.report({'INFO'}, tr(f"已创建组：{grp.name}", f"Created Group: {grp.name}"))
        return {'FINISHED'}



# ---------------------------------------------------------------------------
# 2. Enter Group / Exit Group / Double-Click Smart Navigation
# ---------------------------------------------------------------------------

class SU_OT_enter_group(Operator):
    bl_idname = "su_group.enter_group"
    bl_label = "进入组 (Edit Group)"
    bl_description = "打开当前选中的组或组件以编辑其内部物体（支持多层嵌套）"
    bl_options = {'REGISTER', 'UNDO'}

    group_name: StringProperty(
        name="Target Group Name",
        default="",
        options={'SKIP_SAVE'},
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        scene = context.scene
        target = scene.objects.get(self.group_name) if self.group_name else None

        if target is None:
            active = context.active_object
            if active is not None:
                if utils.is_group(active):
                    target = active
                else:
                    target = utils.get_top_closed_group(active, scene)

        if target is None:
            for obj in context.selected_objects:
                cand = obj if utils.is_group(obj) else utils.get_top_closed_group(obj, scene)
                if cand is not None:
                    target = cand
                    break

        if target is None or not utils.is_group(target):
            self.report({'WARNING'}, tr("请先选择一个组或组件", "Please select a group or component first"))
            return {'CANCELLED'}

        if utils.is_locked(target):
            self.report({'WARNING'}, tr(f"组 '{target.name}' 已锁定，请先解锁再编辑", f"Group '{target.name}' is locked; unlock it first"))
            return {'CANCELLED'}

        stack = utils.get_edit_stack(scene)
        if target in stack:
            # Already open; truncate stack to this level
            idx = stack.index(target)
            stack = stack[: idx + 1]
        else:
            # Ensure all ancestor groups are also on the stack
            ancestors = utils.get_ancestor_groups(target)
            stack = ancestors + [target]

        utils.set_edit_stack(scene, stack)
        utils.apply_isolation_state(scene)

        # Deselect the group empty itself so user can immediately click/edit children
        bpy.ops.object.select_all(action='DESELECT')
        children = list(target.children)
        if children:
            context.view_layer.objects.active = children[0]

        self.report({'INFO'}, tr(f"已进入组：{target.name}", f"Entered Group: {target.name}"))
        return {'FINISHED'}


class SU_OT_exit_group(Operator):
    bl_idname = "su_group.exit_group"
    bl_label = "退出组 (Exit Group)"
    bl_description = "退出当前正在编辑的组（退出组件时自动同步其他实例）"
    bl_options = {'REGISTER', 'UNDO'}

    to_root: BoolProperty(
        name="退出到根层级",
        description="一次性退出所有嵌套组并返回场景根层级",
        default=False,
        options={'SKIP_SAVE'},
    )

    @classmethod
    def poll(cls, context):
        return bool(utils.get_edit_stack(context.scene))

    def execute(self, context):
        _ensure_object_mode(context)
        scene = context.scene
        stack = utils.get_edit_stack(scene)
        if not stack:
            return {'CANCELLED'}

        prefs = utils.get_prefs()
        auto_sync = prefs.auto_sync_components_on_exit if prefs else True
        auto_purge = prefs.auto_purge_empty if prefs else False

        exited_groups = list(reversed(stack)) if self.to_root else [stack[-1]]
        new_stack = [] if self.to_root else stack[:-1]

        synced_total = 0
        last_valid_group = None

        for grp in exited_groups:
            if grp is None or grp.name not in bpy.data.objects:
                continue
            utils.update_group_origin_dynamic(grp, scene)
            if auto_sync and utils.is_component(grp):
                synced_total += utils.sync_component_instances(grp, context)
            if auto_purge and len(grp.children) == 0:
                bpy.data.objects.remove(grp, do_unlink=True)
            else:
                last_valid_group = grp

        utils.set_edit_stack(scene, new_stack)
        utils.apply_isolation_state(scene)

        # Select the group we just exited (just like SketchUp!)
        bpy.ops.object.select_all(action='DESELECT')
        if last_valid_group is not None and last_valid_group.name in scene.objects:
            last_valid_group.hide_select = False
            last_valid_group.select_set(True)
            context.view_layer.objects.active = last_valid_group

        if synced_total > 0:
            self.report(
                {'INFO'},
                tr(
                    f"已退出组并同步 {synced_total} 个组件实例",
                    f"Exited group and synced {synced_total} component instance(s)",
                ),
            )
        else:
            self.report({'INFO'}, tr("已退出当前组", "Exited group"))
        return {'FINISHED'}


class SU_OT_double_click_handler(Operator):
    bl_idname = "su_group.double_click"
    bl_label = "SketchUp 双击进出组"
    bl_description = "双击组进入编辑，双击空白处或组外区域退出当前组"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        prefs = utils.get_prefs()
        if prefs and not prefs.enable_double_click:
            return {'PASS_THROUGH'}

        if context.area is None or context.area.type != 'VIEW_3D':
            return {'PASS_THROUGH'}
        if context.mode != 'OBJECT':
            return {'PASS_THROUGH'}

        region = context.region
        rv3d = context.region_data
        if region is None or rv3d is None:
            return {'PASS_THROUGH'}

        coord = (event.mouse_region_x, event.mouse_region_y)
        origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
        direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)

        scene = context.scene
        depsgraph = context.evaluated_depsgraph_get()
        hit, _loc, _norm, _idx, hit_obj, _mat = scene.ray_cast(depsgraph, origin, direction)

        active_edit = utils.get_active_edit_group(scene)

        if hit and hit_obj is not None:
            # Resolve original object from evaluated object if needed
            orig_obj = scene.objects.get(hit_obj.name, hit_obj)
            closed_grp = utils.get_top_closed_group(orig_obj, scene)

            if active_edit is not None:
                # If clicked something outside the active edit group, exit group
                if not utils.is_descendant_of(orig_obj, active_edit) and orig_obj != active_edit:
                    bpy.ops.su_group.exit_group()
                    return {'FINISHED'}
                # Clicked a nested closed group inside active_edit -> enter it!
                if closed_grp is not None and closed_grp != active_edit:
                    bpy.ops.su_group.enter_group(group_name=closed_grp.name)
                    return {'FINISHED'}
                return {'PASS_THROUGH'}
            else:
                # At root level: if clicked a group, enter it!
                if closed_grp is not None:
                    bpy.ops.su_group.enter_group(group_name=closed_grp.name)
                    return {'FINISHED'}
                return {'PASS_THROUGH'}
        else:
            # Double-clicked empty space: if inside a group, exit!
            if active_edit is not None:
                bpy.ops.su_group.exit_group()
                return {'FINISHED'}
            # Also handle double-clicking when a group empty is active
            if context.active_object and utils.is_group(context.active_object):
                return {'PASS_THROUGH'}
            return {'PASS_THROUGH'}


# ---------------------------------------------------------------------------
# 3. Explode / Lock / Make Unique / Convert
# ---------------------------------------------------------------------------

class SU_OT_explode_group(Operator):
    bl_idname = "su_group.explode_group"
    bl_label = "炸开组 (Explode)"
    bl_description = "解散选中的组或组件，保留子物体当前世界变换并移除组容器"
    bl_options = {'REGISTER', 'UNDO'}

    recursive: BoolProperty(
        name="彻底炸开所有嵌套组",
        description="递归解散内部所有嵌套子组",
        default=False,
        options={'SKIP_SAVE'},
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_group(o) for o in context.selected_objects)

    def _explode_one(self, grp: bpy.types.Object, new_children_out: List[bpy.types.Object]) -> None:
        parent_grp = grp.parent
        children = list(grp.children)
        for child in children:
            utils.parent_keep_transform(child, parent_grp)
            if self.recursive and utils.is_group(child) and not utils.is_locked(child):
                self._explode_one(child, new_children_out)
            else:
                new_children_out.append(child)
        bpy.data.objects.remove(grp, do_unlink=True)

    def execute(self, context):
        groups = [o for o in context.selected_objects if utils.is_group(o)]
        unlocked = [g for g in groups if not utils.is_locked(g)]
        if not unlocked:
            self.report({'WARNING'}, tr("选中的组已锁定，请先解锁再炸开", "Selected group(s) are locked"))
            return {'CANCELLED'}

        released: List[bpy.types.Object] = []
        for grp in unlocked:
            if grp.name in bpy.data.objects:
                self._explode_one(grp, released)

        bpy.ops.object.select_all(action='DESELECT')
        for obj in released:
            if obj.name in context.scene.objects:
                obj.select_set(True)
        if released and released[0].name in context.scene.objects:
            context.view_layer.objects.active = released[0]

        self.report({'INFO'}, tr(f"已炸开 {len(unlocked)} 个组", f"Exploded {len(unlocked)} group(s)"))
        return {'FINISHED'}


class SU_OT_toggle_lock(Operator):
    bl_idname = "su_group.toggle_lock"
    bl_label = "锁定 / 解锁组 (Lock / Unlock)"
    bl_description = "锁定组以防止误移动、编辑或炸开（SketchUp 红色锁定框）"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_group(o) for o in context.selected_objects)

    def execute(self, context):
        groups = [o for o in context.selected_objects if utils.is_group(o)]
        if not groups:
            return {'CANCELLED'}

        # If any selected group is unlocked, lock all; otherwise unlock all
        target_lock = any(not bool(g.get(utils.PROP_LOCKED, False)) for g in groups)
        for grp in groups:
            utils.set_group_locked(grp, target_lock)

        state_str = tr("已锁定", "Locked") if target_lock else tr("已解锁", "Unlocked")
        self.report({'INFO'}, f"{state_str} {len(groups)} " + tr("个组", "group(s)"))
        return {'FINISHED'}


class SU_OT_make_unique(Operator):
    bl_idname = "su_group.make_unique"
    bl_label = "设为唯一 (Make Unique)"
    bl_description = "断开选中实例组与其他实例的关联，转为独立普通组"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_component(o) for o in context.selected_objects)

    def execute(self, context):
        comps = [o for o in context.selected_objects if utils.is_component(o) and not utils.is_locked(o)]
        if not comps:
            self.report({'WARNING'}, tr("没有可设为唯一的未锁定实例组", "No unlocked instance group selected"))
            return {'CANCELLED'}

        for comp in comps:
            utils.make_component_unique(comp)

        # Force immediate 3D Viewport redraw so bounding box color updates to blue right away
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()

        self.report({'INFO'}, tr(f"已将 {len(comps)} 个实例组设为唯一（已转为普通组）", f"Made {len(comps)} instance group(s) unique"))
        return {'FINISHED'}


class SU_OT_convert_group_type(Operator):
    bl_idname = "su_group.convert_type"
    bl_label = "组 ↔ 组件 转换"
    bl_description = "将普通组转换为组件，或将组件转换为独立普通组"
    bl_options = {'REGISTER', 'UNDO'}

    target_type: EnumProperty(
        name="目标类型",
        items=[
            ('COMPONENT', "转为组件 (To Component)", "Convert group to reusable component"),
            ('GROUP', "转为普通组 (To Group)", "Convert component to standalone group"),
        ],
        default='COMPONENT',
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_group(o) for o in context.selected_objects)

    def execute(self, context):
        groups = [o for o in context.selected_objects if utils.is_group(o) and not utils.is_locked(o)]
        if not groups:
            return {'CANCELLED'}

        for grp in groups:
            if self.target_type == 'COMPONENT':
                grp[utils.PROP_GROUP_TYPE] = 'COMPONENT'
                if not grp.get(utils.PROP_COMP_ID):
                    grp[utils.PROP_COMP_ID] = str(uuid.uuid4())
            else:
                if utils.is_component(grp):
                    utils.make_component_unique(grp)
                grp[utils.PROP_GROUP_TYPE] = 'GROUP'
                grp[utils.PROP_COMP_ID] = ""

        label = tr("组件", "Component") if self.target_type == 'COMPONENT' else tr("普通组", "Group")
        self.report({'INFO'}, tr(f"已将 {len(groups)} 个对象转为{label}", f"Converted {len(groups)} object(s) to {label}"))
        return {'FINISHED'}


class SU_OT_sync_component(Operator):
    bl_idname = "su_group.sync_component"
    bl_label = "同步组件实例 (Sync Instances)"
    bl_description = "以当前活动组件为基准，立即同步所有同类组件实例"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if context.mode != 'OBJECT':
            return False
        active_edit = utils.get_active_edit_group(context.scene)
        if active_edit and utils.is_component(active_edit):
            return True
        return context.active_object is not None and utils.is_component(context.active_object)

    def execute(self, context):
        src = utils.get_active_edit_group(context.scene)
        if src is None or not utils.is_component(src):
            src = context.active_object
        count = utils.sync_component_instances(src, context)
        self.report({'INFO'}, tr(f"已同步 {count} 个组件实例", f"Synced {count} component instance(s)"))
        return {'FINISHED'}


class SU_OT_select_instances(Operator):
    bl_idname = "su_group.select_instances"
    bl_label = "全选同类组件 (Select Instances)"
    bl_description = "选中场景中所有与当前组件关联的同类实例"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == 'OBJECT'
            and context.active_object is not None
            and utils.is_component(context.active_object)
        )

    def execute(self, context):
        comp_id = utils.get_comp_id(context.active_object)
        instances = utils.get_component_instances(comp_id, context.scene)
        bpy.ops.object.select_all(action='DESELECT')
        for inst in instances:
            inst.select_set(True)
        if instances:
            context.view_layer.objects.active = instances[0]
        self.report({'INFO'}, tr(f"已选中 {len(instances)} 个同类组件实例", f"Selected {len(instances)} instance(s)"))
        return {'FINISHED'}


class SU_OT_duplicate_group(Operator):
    bl_idname = "su_group.duplicate_group"
    bl_label = "智能复制组 / 组件"
    bl_description = "复制选中的组（独立副本）或组件（关联实例）"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_group(o) for o in context.selected_objects)

    def execute(self, context):
        groups = [o for o in context.selected_objects if utils.is_group(o)]
        created = []
        for grp in groups:
            new_grp = utils.duplicate_group_object(grp, context)
            created.append(new_grp)

        bpy.ops.object.select_all(action='DESELECT')
        for obj in created:
            obj.select_set(True)
        if created:
            context.view_layer.objects.active = created[-1]

        self.report({'INFO'}, tr(f"已复制 {len(created)} 个组/组件", f"Duplicated {len(created)} group(s)/component(s)"))
        return {'FINISHED'}


# ---------------------------------------------------------------------------
# 4. Membership, Origin, Paste-in-Place, Purge
# ---------------------------------------------------------------------------

class SU_OT_add_to_group(Operator):
    bl_idname = "su_group.add_to_group"
    bl_label = "添加到活动组 (Add to Group)"
    bl_description = "将选中的其他物体加入到当前活动（最后选中）的组中"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == 'OBJECT'
            and context.active_object is not None
            and utils.is_group(context.active_object)
            and len(context.selected_objects) >= 2
        )

    def execute(self, context):
        target_grp = context.active_object
        if utils.is_locked(target_grp):
            self.report({'WARNING'}, tr("目标组已锁定", "Target group is locked"))
            return {'CANCELLED'}

        added = 0
        for obj in list(context.selected_objects):
            if obj == target_grp:
                continue
            if utils.is_descendant_of(target_grp, obj):
                continue  # Prevent cyclic parenting
            utils.parent_keep_transform(obj, target_grp)
            added += 1

        context.view_layer.update()
        utils.update_group_origin_dynamic(target_grp, context.scene)

        synced = 0
        if added > 0 and utils.is_component(target_grp):
            synced = utils.sync_component_instances(target_grp, context)

        # Keep the target group cleanly selected
        bpy.ops.object.select_all(action='DESELECT')
        target_grp.select_set(True)
        context.view_layer.objects.active = target_grp

        if synced > 0:
            self.report(
                {'INFO'},
                tr(
                    f"已将 {added} 个物体加入 {target_grp.name}，并同步更新 {synced} 个同类实例组",
                    f"Added {added} object(s) to {target_grp.name} and synced {synced} instance(s)",
                ),
            )
        else:
            self.report({'INFO'}, tr(f"已将 {added} 个物体加入 {target_grp.name}", f"Added {added} object(s) to {target_grp.name}"))
        return {'FINISHED'}


class SU_OT_remove_from_group(Operator):
    bl_idname = "su_group.remove_from_group"
    bl_label = "移出当前组 (Remove from Group)"
    bl_description = "将选中的组内物体移出到上一层级（保留世界坐标）"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return (
            context.mode == 'OBJECT'
            and any(utils.get_parent_group(o) is not None for o in context.selected_objects)
        )

    def execute(self, context):
        moved = 0
        affected_groups = set()
        for obj in list(context.selected_objects):
            parent_grp = utils.get_parent_group(obj)
            if parent_grp is None or utils.is_locked(parent_grp):
                continue
            grandparent = parent_grp.parent
            utils.parent_keep_transform(obj, grandparent)
            affected_groups.add(parent_grp)
            moved += 1

        context.view_layer.update()
        synced_total = 0
        for grp in affected_groups:
            utils.update_group_origin_dynamic(grp, context.scene)
            if utils.is_component(grp):
                synced_total += utils.sync_component_instances(grp, context)

        if synced_total > 0:
            self.report(
                {'INFO'},
                tr(
                    f"已将 {moved} 个物体移出到上一级，并同步更新 {synced_total} 个同类实例组",
                    f"Removed {moved} object(s) and synced {synced_total} instance(s)",
                ),
            )
        else:
            self.report({'INFO'}, tr(f"已将 {moved} 个物体移出到上一级", f"Removed {moved} object(s) from group"))
        return {'FINISHED'}


class SU_OT_reset_origin(Operator):
    bl_idname = "su_group.reset_origin"
    bl_label = "重设组坐标轴原点 (Reset Origin)"
    bl_description = "按所选对齐方式重设组原点位置，不改变子物体世界位置"
    bl_options = {'REGISTER', 'UNDO'}

    origin_mode: EnumProperty(
        name="原点位置",
        items=[
            ('MIN_CORNER', "左下前角 (SU默认)", "Bounding box minimum corner"),
            ('BOTTOM_CENTER', "底面中心", "Bounding box bottom center"),
            ('CENTER', "几何中心", "Bounding box center"),
            ('ACTIVE', "活动物体", "Active object origin"),
            ('CURSOR', "3D 游标", "3D Cursor location"),
        ],
        default='MIN_CORNER',
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(utils.is_group(o) for o in context.selected_objects)

    def execute(self, context):
        groups = [o for o in context.selected_objects if utils.is_group(o) and not utils.is_locked(o)]
        for grp in groups:
            members = list(grp.children)
            if not members:
                continue
            new_loc = utils.compute_origin_location(members, self.origin_mode, context)
            utils.reposition_group_origin(grp, new_loc)

        self.report({'INFO'}, tr(f"已重设 {len(groups)} 个组的原点", f"Reset origin for {len(groups)} group(s)"))
        return {'FINISHED'}



class SU_OT_purge_empty_groups(Operator):
    bl_idname = "su_group.purge_empty"
    bl_label = "清理空组 (Purge Empty Groups)"
    bl_description = "删除场景中不包含任何子物体的空组容器"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        removed = 0
        # Repeat until no more empty groups (handles nested empty groups)
        while True:
            empties = [
                o for o in context.scene.objects
                if utils.is_group(o) and len(o.children) == 0 and not utils.is_locked(o)
            ]
            if not empties:
                break
            for emp in empties:
                bpy.data.objects.remove(emp, do_unlink=True)
                removed += 1

        self.report({'INFO'}, tr(f"已清理 {removed} 个空组", f"Purged {removed} empty group(s)"))
        return {'FINISHED'}


class SU_OT_select_group_from_list(Operator):
    bl_idname = "su_group.select_from_list"
    bl_label = "选中/进入指定组"
    bl_description = "从组列表选中该组，或直接进入编辑"
    bl_options = {'REGISTER', 'UNDO'}

    group_name: StringProperty(name="Group Name")
    enter_immediately: BoolProperty(name="Enter Immediately", default=False)

    def execute(self, context):
        _ensure_object_mode(context)
        grp = context.scene.objects.get(self.group_name)
        if grp is None or not utils.is_group(grp):
            return {'CANCELLED'}

        if self.enter_immediately:
            return bpy.ops.su_group.enter_group(group_name=grp.name)

        # Exit to the parent level of grp so it can be cleanly selected
        ancestors = utils.get_ancestor_groups(grp)
        utils.set_edit_stack(context.scene, ancestors)
        utils.apply_isolation_state(context.scene)

        bpy.ops.object.select_all(action='DESELECT')
        grp.hide_viewport = False
        grp.hide_select = False
        grp.select_set(True)
        context.view_layer.objects.active = grp
        return {'FINISHED'}


class SU_OT_toggle_hide_rest(Operator):
    bl_idname = "su_group.toggle_hide_rest"
    bl_label = "切换隐藏其余模型 (Toggle Hide Rest)"
    bl_description = "在「隐藏其余模型」与「线框淡化外部」之间一键切换"
    bl_options = {'REGISTER'}

    def execute(self, context):
        scene = context.scene
        if scene.su_isolation_mode == 'HIDE_REST':
            scene.su_isolation_mode = 'WIRE_REST'
            msg = tr("已切换为：线框淡化外部", "Switched to: Wireframe Rest of Model")
        else:
            scene.su_isolation_mode = 'HIDE_REST'
            msg = tr("已切换为：隐藏其余模型", "Switched to: Hide Rest of Model")
        utils.apply_isolation_state(scene)
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class SU_OT_reset_keymaps(Operator):
    bl_idname = "su_group.reset_keymaps"
    bl_label = "恢复默认快捷键 (Reset Default Shortcuts)"
    bl_description = "将所有 SketchUp 打组插件快捷键还原为默认配置"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        from . import keymaps
        count = keymaps.reset_user_keymaps()
        self.report({'INFO'}, tr(f"已恢复 {count} 项默认快捷键", f"Reset {count} shortcut(s) to default"))
        return {'FINISHED'}


class SU_OT_open_preferences(Operator):
    bl_idname = "su_group.open_preferences"
    bl_label = "打开快捷键与插件设置"
    bl_description = "打开 Blender 偏好设置并直接定位到 SketchUp Groups 的快捷键自定义面板"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        try:
            bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
            context.preferences.active_section = 'ADDONS'
            bpy.ops.preferences.addon_show(module=__package__)
        except Exception:
            try:
                bpy.ops.preferences.addon_show(module=__package__)
            except Exception:
                self.report({'WARNING'}, tr("请手动打开 编辑 -> 偏好设置 -> 插件 -> SketchUp Groups", "Please open Preferences -> Add-ons -> SketchUp Groups"))
                return {'CANCELLED'}
        return {'FINISHED'}


class SU_OT_delete_group(Operator):
    bl_idname = "su_group.delete_group"
    bl_label = "删除整组及子物体 (Delete Group & Contents)"
    bl_description = "删除选中的组以及组内所有子物体和嵌套子组（未选中组时自动回退原生删除）"
    bl_options = {'REGISTER', 'UNDO'}

    confirm: BoolProperty(
        name="删除前确认",
        default=False,
        options={'SKIP_SAVE'},
    )

    def invoke(self, context, event):
        if context.mode != 'OBJECT':
            return {'PASS_THROUGH'}
        selected = list(context.selected_objects)
        if not any(utils.is_group(o) for o in selected):
            return {'PASS_THROUGH'}

        if self.confirm:
            return context.window_manager.invoke_confirm(self, event)
        return self.execute(context)

    def execute(self, context):
        selected = list(context.selected_objects)
        if not selected:
            return {'CANCELLED'}

        to_delete = set()
        locked_skipped = 0

        for obj in selected:
            if utils.is_locked(obj):
                locked_skipped += 1
                continue
            to_delete.add(obj)
            if utils.is_group(obj):
                for desc in utils.get_group_members(obj, recursive=True):
                    to_delete.add(desc)

        if not to_delete:
            if locked_skipped > 0:
                self.report({'WARNING'}, tr("选中的组已锁定，请先解锁再删除", "Selected group(s) are locked"))
            return {'CANCELLED'}

        # Track parent groups whose children are being deleted for dynamic origin update
        parent_groups = set()
        for obj in to_delete:
            pg = utils.get_parent_group(obj)
            if pg is not None and pg not in to_delete:
                parent_groups.add(pg)

        count = len(to_delete)
        # Remove objects cleanly using Blender's data API (Undo-safe in REGISTER+UNDO)
        for obj in list(to_delete):
            if obj.name in bpy.data.objects:
                bpy.data.objects.remove(obj, do_unlink=True)

        # Refresh parent group origins if any child was deleted inside an open group
        for pg in parent_groups:
            if pg.name in bpy.data.objects:
                utils.update_group_origin_dynamic(pg, context.scene)

        # Clean up edit stack if an active open group was removed
        utils.get_edit_stack(context.scene)

        if locked_skipped > 0:
            self.report(
                {'INFO'},
                tr(
                    f"已删除 {count} 个物体（跳过 {locked_skipped} 个已锁定组）",
                    f"Deleted {count} object(s) (skipped {locked_skipped} locked)",
                ),
            )
        else:
            self.report({'INFO'}, tr(f"已删除整组及内部共 {count} 个物体", f"Deleted {count} object(s)"))
        return {'FINISHED'}


class SU_OT_duplicate_move(Operator):
    bl_idname = "su_group.duplicate_move"
    bl_label = "复制整组并移动 (Duplicate Group & Move)"
    bl_description = "Shift+D 独立复制整组及内部模型并跟随鼠标移动；Alt+D 实例复制并关联同步"
    bl_options = {'REGISTER', 'UNDO'}

    linked: BoolProperty(
        name="实例复制 (Linked Instance)",
        description="启用时与原组共享网格数据并关联为同类组件（同 Alt+D）",
        default=False,
        options={'SKIP_SAVE'},
    )

    def _duplicate_selection(self, context):
        selected = list(context.selected_objects)
        if not selected:
            return []

        # Avoid duplicating descendants whose ancestor is already selected
        selected_set = set(selected)
        top_selected = []
        for obj in selected:
            has_sel_ancestor = False
            curr = obj.parent
            while curr is not None:
                if curr in selected_set:
                    has_sel_ancestor = True
                    break
                curr = curr.parent
            if not has_sel_ancestor:
                top_selected.append(obj)

        prev_active = context.active_object
        new_active = None
        created_roots = []

        for obj in top_selected:
            if utils.is_group(obj):
                dup = utils.duplicate_group_object(obj, context, as_linked_instance=self.linked)
            else:
                dup = obj.copy()
                if obj.data is not None and not self.linked:
                    dup.data = obj.data.copy()
                target_cols = list(obj.users_collection) or [context.collection]
                for col in target_cols:
                    if dup.name not in col.objects:
                        col.objects.link(dup)
                if obj.parent is not None:
                    utils.parent_keep_transform(dup, obj.parent)
                else:
                    dup.matrix_world = obj.matrix_world.copy()

            created_roots.append(dup)
            if obj == prev_active:
                new_active = dup

        bpy.ops.object.select_all(action='DESELECT')
        for obj in created_roots:
            obj.select_set(True)
        if new_active is not None:
            context.view_layer.objects.active = new_active
        elif created_roots:
            context.view_layer.objects.active = created_roots[-1]

        context.view_layer.update()
        return created_roots

    def invoke(self, context, event):
        if context.mode != 'OBJECT':
            return {'PASS_THROUGH'}
        selected = list(context.selected_objects)
        if not any(utils.is_group(o) for o in selected):
            return {'PASS_THROUGH'}

        created = self._duplicate_selection(context)
        if not created:
            return {'CANCELLED'}

        # Enter native Blender interactive mouse translate immediately (like Shift+D / Alt+D)
        return bpy.ops.transform.translate('INVOKE_DEFAULT')

    def execute(self, context):
        created = self._duplicate_selection(context)
        if not created:
            return {'CANCELLED'}
        return {'FINISHED'}


class SU_OT_hide_group(Operator):
    bl_idname = "su_group.hide_group"
    bl_label = "隐藏整组及子物体 (Hide Group)"
    bl_description = "按 H 隐藏选中的组及组内全部子物体（在实例组内隐藏时实时同步到所有同类实例组）"
    bl_options = {'REGISTER', 'UNDO'}

    unselected: BoolProperty(
        name="隐藏未选中项 (Hide Unselected)",
        default=False,
        options={'SKIP_SAVE'},
    )

    def invoke(self, context, event):
        if context.mode != 'OBJECT':
            return {'PASS_THROUGH'}
        selected = list(context.selected_objects)
        if not selected:
            return {'PASS_THROUGH'}
        active_edit = utils.get_active_edit_group(context.scene)
        in_instance = active_edit is not None and utils.is_component(active_edit)
        if not any(utils.is_group(o) for o in selected) and not in_instance:
            return {'PASS_THROUGH'}
        return self.execute(context)

    def execute(self, context):
        selected = list(context.selected_objects)
        if not selected:
            return {'CANCELLED'}

        scene = context.scene
        active_edit = utils.get_active_edit_group(scene)
        in_instance = active_edit is not None and utils.is_component(active_edit)

        # Collect selected objects + all recursive members of selected groups
        selected_tree = set()
        for obj in selected:
            selected_tree.add(obj)
            if utils.is_group(obj):
                for desc in utils.get_group_members(obj, recursive=True):
                    selected_tree.add(desc)

        hidden_count = 0
        if not self.unselected:
            for obj in selected_tree:
                if obj.name in context.view_layer.objects:
                    obj.hide_set(True)
                    hidden_count += 1
        else:
            keep_visible = set(selected_tree)
            for obj in selected:
                for anc in utils.get_ancestor_groups(obj):
                    keep_visible.add(anc)

            # When inside an open group, Shift+H only hides unselected siblings inside the active group
            scope_objs = utils.get_group_members(active_edit, recursive=True) if active_edit is not None else context.view_layer.objects
            for obj in scope_objs:
                if obj.name in context.view_layer.objects and obj not in keep_visible and not obj.hide_get():
                    obj.hide_set(True)
                    hidden_count += 1

        # If editing inside an instance group, sync hidden state to all sibling instances immediately
        synced = 0
        if in_instance:
            synced = utils.sync_component_instances(active_edit, context)
            utils.apply_isolation_state(scene)

        if synced > 0:
            self.report(
                {'INFO'},
                tr(
                    f"已隐藏 {hidden_count} 个物体，并同步隐藏 {synced} 个同类实例组中的对应物体",
                    f"Hidden {hidden_count} object(s) and synced {synced} instance(s)",
                ),
            )
        else:
            self.report({'INFO'}, tr(f"已隐藏 {hidden_count} 个物体", f"Hidden {hidden_count} object(s)"))

        return {'FINISHED'}


class SU_OT_unhide_in_group(Operator):
    bl_idname = "su_group.unhide_in_group"
    bl_label = "取消组内隐藏并同步实例 (Unhide in Group)"
    bl_description = "在打开的实例组内按 Alt+H 取消隐藏组内物体并同步显示所有同类实例组中的对应物体"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        if context.mode != 'OBJECT':
            return {'PASS_THROUGH'}
        active_edit = utils.get_active_edit_group(context.scene)
        if active_edit is None or not utils.is_component(active_edit):
            return {'PASS_THROUGH'}
        return self.execute(context)

    def execute(self, context):
        scene = context.scene
        active_edit = utils.get_active_edit_group(scene)
        if active_edit is None:
            return {'CANCELLED'}

        unhidden = 0
        for obj in utils.get_group_members(active_edit, recursive=True):
            if obj.name in context.view_layer.objects and obj.hide_get():
                obj.hide_set(False)
                unhidden += 1

        synced = 0
        if utils.is_component(active_edit):
            synced = utils.sync_component_instances(active_edit, context)
            utils.apply_isolation_state(scene)

        self.report(
            {'INFO'},
            tr(
                f"已取消隐藏组内 {unhidden} 个物体并同步 {synced} 个实例组",
                f"Unhidden {unhidden} object(s) and synced {synced} instance(s)",
            ),
        )
        return {'FINISHED'}


CLASSES = (
    SU_OT_make_group,
    SU_OT_enter_group,
    SU_OT_exit_group,
    SU_OT_double_click_handler,
    SU_OT_explode_group,
    SU_OT_toggle_lock,
    SU_OT_make_unique,
    SU_OT_convert_group_type,
    SU_OT_sync_component,
    SU_OT_select_instances,
    SU_OT_duplicate_group,
    SU_OT_add_to_group,
    SU_OT_remove_from_group,
    SU_OT_reset_origin,
    SU_OT_purge_empty_groups,
    SU_OT_select_group_from_list,
    SU_OT_toggle_hide_rest,
    SU_OT_reset_keymaps,
    SU_OT_open_preferences,
    SU_OT_delete_group,
    SU_OT_duplicate_move,
    SU_OT_hide_group,
    SU_OT_unhide_in_group,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
