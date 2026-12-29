# SPDX-License-Identifier: GPL-3.0-or-later
"""Depsgraph event handlers for SketchUp-like auto group selection, auto-parenting, and dynamic origin."""

import bpy
from bpy.app.handlers import persistent

from . import utils

_is_handling = False
_known_scene_object_names = set()


@persistent
def _on_depsgraph_update(scene, depsgraph):
    global _is_handling, _known_scene_object_names

    if _is_handling:
        return

    context = bpy.context
    if context is None or context.scene is None:
        return
    if context.mode != 'OBJECT':
        return

    _is_handling = True
    try:
        current_names = {obj.name for obj in scene.objects}
        edit_stack = utils.get_edit_stack(scene)
        active_edit = edit_stack[-1] if edit_stack else None
        prefs = utils.get_prefs()
        auto_parent = prefs.auto_parent_new_objects if prefs else True

        # 1. Auto-parent newly created root objects into currently open group
        if active_edit is not None and auto_parent and _known_scene_object_names:
            new_names = current_names - _known_scene_object_names
            for name in new_names:
                obj = scene.objects.get(name)
                if obj is None or obj == active_edit:
                    continue
                if obj.parent is None and not utils.is_descendant_of(active_edit, obj):
                    utils.parent_keep_transform(obj, active_edit)

        _known_scene_object_names = current_names

        # 2. Dynamically update origins of currently open group(s) when children change
        if edit_stack and (prefs is None or prefs.auto_update_group_origin):
            for grp in reversed(edit_stack):
                utils.update_group_origin_dynamic(grp, scene)

        # 3. Auto-select whole closed group when clicking any child inside it
        if not scene.su_auto_select_group:
            return

        view_layer = context.view_layer
        selected = list(context.selected_objects)
        if not selected:
            return

        active_obj = view_layer.objects.active
        redirected_any = False

        for obj in selected:
            closed_grp = utils.get_top_closed_group(obj, scene)
            if closed_grp is not None and closed_grp != obj:
                obj.select_set(False)
                if not closed_grp.hide_viewport and not closed_grp.hide_select:
                    closed_grp.select_set(True)
                    if obj == active_obj:
                        view_layer.objects.active = closed_grp
                redirected_any = True

        if not redirected_any and active_obj is not None:
            closed_grp = utils.get_top_closed_group(active_obj, scene)
            if closed_grp is not None and closed_grp != active_obj and closed_grp.select_get():
                view_layer.objects.active = closed_grp

    except Exception:
        pass
    finally:
        _is_handling = False


@persistent
def _on_load_post(_dummy):
    global _known_scene_object_names
    try:
        if bpy.context and bpy.context.scene:
            _known_scene_object_names = {o.name for o in bpy.context.scene.objects}
            prefs = utils.get_prefs()
            if prefs and hasattr(bpy.context.scene, "su_origin_mode"):
                bpy.context.scene.su_origin_mode = prefs.default_origin_mode
    except Exception:
        _known_scene_object_names = set()


def register():
    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)


def unregister():
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
