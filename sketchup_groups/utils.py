# SPDX-License-Identifier: GPL-3.0-or-later
"""Core data model, hierarchy helpers, bounding box math, isolation, and component sync."""

import json
import uuid
from typing import Dict, List, Optional, Set, Tuple

import bpy
from mathutils import Matrix, Vector

# Custom property keys stored on group Empty objects
PROP_IS_GROUP = "su_is_group"
PROP_GROUP_TYPE = "su_group_type"   # 'GROUP' or 'COMPONENT'
PROP_COMP_ID = "su_comp_id"         # UUID string shared by linked component instances
PROP_LOCKED = "su_locked"           # bool


# ---------------------------------------------------------------------------
# Basic Predicates & Getters
# ---------------------------------------------------------------------------

def get_prefs():
    try:
        return bpy.context.preferences.addons[__package__].preferences
    except Exception:
        return None



def get_effective_origin_mode(scene: Optional[bpy.types.Scene] = None) -> str:
    """Return the active origin mode, keeping AddonPreferences and Scene unified."""
    prefs = get_prefs()
    if prefs is not None and hasattr(prefs, "default_origin_mode"):
        return prefs.default_origin_mode
    if scene is not None and hasattr(scene, "su_origin_mode"):
        return scene.su_origin_mode
    return 'MIN_CORNER'


def is_group(obj: Optional[bpy.types.Object]) -> bool:
    """Return True if obj is a SketchUp Group or Component container."""
    return (
        obj is not None
        and obj.type == 'EMPTY'
        and bool(obj.get(PROP_IS_GROUP, False))
    )


def get_group_type(obj: Optional[bpy.types.Object]) -> str:
    if not is_group(obj):
        return ""
    return str(obj.get(PROP_GROUP_TYPE, 'GROUP'))


def is_component(obj: Optional[bpy.types.Object]) -> bool:
    return is_group(obj) and get_group_type(obj) == 'COMPONENT'


def get_comp_id(obj: Optional[bpy.types.Object]) -> str:
    if not is_component(obj):
        return ""
    return str(obj.get(PROP_COMP_ID, ""))


def is_locked(obj: Optional[bpy.types.Object]) -> bool:
    if obj is None:
        return False
    if is_group(obj) and bool(obj.get(PROP_LOCKED, False)):
        return True
    # Check ancestor groups
    parent = obj.parent
    while parent is not None:
        if is_group(parent) and bool(parent.get(PROP_LOCKED, False)):
            return True
        parent = parent.parent
    return False


def get_parent_group(obj: Optional[bpy.types.Object]) -> Optional[bpy.types.Object]:
    """Return the nearest ancestor SketchUp group of obj (excluding obj itself)."""
    if obj is None:
        return None
    curr = obj.parent
    while curr is not None:
        if is_group(curr):
            return curr
        curr = curr.parent
    return None


def get_ancestor_groups(obj: Optional[bpy.types.Object]) -> List[bpy.types.Object]:
    """Return list of ancestor groups from outermost (root-most) to nearest parent."""
    ancestors = []
    curr = obj.parent if obj else None
    while curr is not None:
        if is_group(curr):
            ancestors.append(curr)
        curr = curr.parent
    ancestors.reverse()
    return ancestors


def get_group_members(group_obj: bpy.types.Object, recursive: bool = True) -> List[bpy.types.Object]:
    """Return direct or recursive children of group_obj."""
    if group_obj is None:
        return []
    result = []
    for child in group_obj.children:
        result.append(child)
        if recursive:
            result.extend(get_group_members(child, recursive=True))
    return result


def get_all_groups_in_scene(scene: bpy.types.Scene) -> List[bpy.types.Object]:
    return [obj for obj in scene.objects if is_group(obj)]


def get_component_instances(comp_id: str, scene: Optional[bpy.types.Scene] = None) -> List[bpy.types.Object]:
    """Return all component containers sharing comp_id."""
    if not comp_id:
        return []
    pool = scene.objects if scene is not None else bpy.data.objects
    return [
        obj for obj in pool
        if is_component(obj) and get_comp_id(obj) == comp_id
    ]


# ---------------------------------------------------------------------------
# Edit Stack Management
# ---------------------------------------------------------------------------

def get_edit_stack(scene: bpy.types.Scene) -> List[bpy.types.Object]:
    """Return valid list of currently open group objects from outermost to innermost."""
    try:
        names = json.loads(scene.su_edit_stack or "[]")
    except Exception:
        names = []
    valid_objs = []
    changed = False
    for name in names:
        obj = scene.objects.get(name)
        if obj is not None and is_group(obj):
            valid_objs.append(obj)
        else:
            changed = True
    if changed:
        set_edit_stack(scene, valid_objs)
    return valid_objs


def set_edit_stack(scene: bpy.types.Scene, stack: List[bpy.types.Object]) -> None:
    scene.su_edit_stack = json.dumps([obj.name for obj in stack if obj is not None])


def get_active_edit_group(scene: bpy.types.Scene) -> Optional[bpy.types.Object]:
    stack = get_edit_stack(scene)
    return stack[-1] if stack else None


def get_top_closed_group(obj: bpy.types.Object, scene: bpy.types.Scene) -> Optional[bpy.types.Object]:
    """
    Given any object in the scene, return the outermost closed group that owns it
    relative to the current edit stack.
    - If obj itself is a closed group directly inside the active edit group, return obj.
    - If obj is inside a closed group below the active edit group, return that closed group.
    - If obj is a loose object directly inside the active edit group (or root), return None.
    """
    stack = get_edit_stack(scene)
    open_set = set(stack)

    chain = get_ancestor_groups(obj)
    if is_group(obj):
        chain.append(obj)

    for grp in chain:
        if grp not in open_set:
            return grp
    return None


def is_descendant_of(obj: bpy.types.Object, ancestor: bpy.types.Object) -> bool:
    curr = obj.parent
    while curr is not None:
        if curr == ancestor:
            return True
        curr = curr.parent
    return False


# ---------------------------------------------------------------------------
# Transform & Parenting Math
# ---------------------------------------------------------------------------

def parent_keep_transform(child: bpy.types.Object, parent: Optional[bpy.types.Object]) -> None:
    """Reparent child to parent (or None for root) while preserving exact world transform."""
    world_mat = child.matrix_world.copy()
    if parent is None:
        child.parent = None
        child.matrix_parent_inverse = Matrix.Identity(4)
        child.matrix_world = world_mat
    else:
        child.parent = parent
        child.matrix_parent_inverse = parent.matrix_world.inverted()
        child.matrix_world = world_mat


def link_to_same_collections(obj: bpy.types.Object, reference_objs: List[bpy.types.Object], fallback_collection) -> None:
    """Link obj into the collection of the first reference object (or fallback_collection)."""
    target_cols = []
    for ref in reference_objs:
        if ref and ref.users_collection:
            target_cols = list(ref.users_collection)
            break
    if not target_cols and fallback_collection is not None:
        target_cols = [fallback_collection]

    for col in target_cols:
        if obj.name not in col.objects:
            col.objects.link(obj)


# ---------------------------------------------------------------------------
# Bounding Box Computation (World & Local Oriented)
# ---------------------------------------------------------------------------

def compute_world_bbox_corners(objects: List[bpy.types.Object]) -> Tuple[Vector, Vector]:
    """Compute axis-aligned world-space (min_co, max_co) covering objects and their descendants."""
    all_objs: Set[bpy.types.Object] = set()
    for obj in objects:
        if obj is None:
            continue
        all_objs.add(obj)
        for desc in get_group_members(obj, recursive=True):
            all_objs.add(desc)

    points: List[Vector] = []
    for obj in all_objs:
        if obj.type == 'EMPTY' and is_group(obj):
            continue
        if obj.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'LATTICE', 'GPENCIL', 'GREASEPENCIL'}:
            mat = obj.matrix_world
            for corner in obj.bound_box:
                points.append(mat @ Vector(corner))
        else:
            points.append(obj.matrix_world.translation.copy())

    if not points:
        if objects and objects[0] is not None:
            loc = objects[0].matrix_world.translation.copy()
            return loc - Vector((0.25, 0.25, 0.25)), loc + Vector((0.25, 0.25, 0.25))
        return Vector((-0.25, -0.25, -0.25)), Vector((0.25, 0.25, 0.25))

    min_x = min(p.x for p in points)
    min_y = min(p.y for p in points)
    min_z = min(p.z for p in points)
    max_x = max(p.x for p in points)
    max_y = max(p.y for p in points)
    max_z = max(p.z for p in points)
    return Vector((min_x, min_y, min_z)), Vector((max_x, max_y, max_z))


def compute_group_obb_world_corners(group_obj: bpy.types.Object) -> List[Vector]:
    """
    Compute the 8 world-space corners of an Oriented Bounding Box (OBB) aligned
    to group_obj's local axes — matching SketchUp's rotating group bounding box.
    """
    members = get_group_members(group_obj, recursive=True)
    inv_group = group_obj.matrix_world.inverted_safe()

    local_points: List[Vector] = []
    for obj in members:
        if obj.type == 'EMPTY' and is_group(obj):
            continue
        rel_mat = inv_group @ obj.matrix_world
        if obj.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'LATTICE', 'GPENCIL', 'GREASEPENCIL'}:
            for corner in obj.bound_box:
                local_points.append(rel_mat @ Vector(corner))
        else:
            local_points.append(rel_mat.translation.copy())

    if not local_points:
        min_co = Vector((-0.25, -0.25, -0.25))
        max_co = Vector((0.25, 0.25, 0.25))
    else:
        min_co = Vector((
            min(p.x for p in local_points),
            min(p.y for p in local_points),
            min(p.z for p in local_points),
        ))
        max_co = Vector((
            max(p.x for p in local_points),
            max(p.y for p in local_points),
            max(p.z for p in local_points),
        ))
        # Slight padding if flat (e.g. single 2D plane) so box stays visible
        eps = 1e-4
        for axis in range(3):
            if abs(max_co[axis] - min_co[axis]) < eps:
                min_co[axis] -= eps
                max_co[axis] += eps

    local_corners = [
        Vector((min_co.x, min_co.y, min_co.z)),  # 0
        Vector((max_co.x, min_co.y, min_co.z)),  # 1
        Vector((max_co.x, max_co.y, min_co.z)),  # 2
        Vector((min_co.x, max_co.y, min_co.z)),  # 3
        Vector((min_co.x, min_co.y, max_co.z)),  # 4
        Vector((max_co.x, min_co.y, max_co.z)),  # 5
        Vector((max_co.x, max_co.y, max_co.z)),  # 6
        Vector((min_co.x, max_co.y, max_co.z)),  # 7
    ]
    mat = group_obj.matrix_world
    return [mat @ c for c in local_corners]


def compute_origin_location(
    objects: List[bpy.types.Object],
    mode: str,
    context: bpy.types.Context,
) -> Vector:
    """Compute target world-space origin location according to mode."""
    if mode == 'CURSOR':
        return context.scene.cursor.location.copy()
    if mode == 'ACTIVE':
        active = context.active_object
        if active is not None and (active in objects or any(is_descendant_of(active, o) for o in objects)):
            return active.matrix_world.translation.copy()
        if objects and objects[0] is not None:
            return objects[0].matrix_world.translation.copy()

    min_co, max_co = compute_world_bbox_corners(objects)
    if mode == 'MIN_CORNER':
        return min_co.copy()
    if mode == 'BOTTOM_CENTER':
        return Vector(((min_co.x + max_co.x) * 0.5, (min_co.y + max_co.y) * 0.5, min_co.z))
    # CENTER
    return (min_co + max_co) * 0.5


def reposition_group_origin(
    group_obj: bpy.types.Object,
    new_world_location: Vector,
    sync_sibling_origins: bool = True,
) -> None:
    """
    Move group_obj's origin to new_world_location without moving any child in world space.
    When group_obj is a linked component instance, also apply the exact same local-space
    origin offset to all unlocked sibling instances so unmoved children stay 100% aligned
    after component synchronization.
    """
    old_world_mat = group_obj.matrix_world.copy()
    delta_local = old_world_mat.inverted_safe() @ new_world_location

    direct_children = list(group_obj.children)
    saved_child_mats = [(c, c.matrix_world.copy()) for c in direct_children]

    # Move group empty
    mat = old_world_mat.copy()
    mat.translation = new_world_location
    group_obj.matrix_world = mat

    # Restore exact world transforms on direct children
    inv_group = group_obj.matrix_world.inverted_safe()
    for child, world_mat in saved_child_mats:
        child.matrix_parent_inverse = inv_group
        child.matrix_world = world_mat

    # Synchronize the exact same local origin shift to all sibling component instances
    if sync_sibling_origins and is_component(group_obj) and delta_local.length > 1e-6:
        comp_id = get_comp_id(group_obj)
        for inst in get_component_instances(comp_id, scene=None):
            if inst == group_obj or is_locked(inst):
                continue
            inst_new_world_loc = inst.matrix_world @ delta_local
            reposition_group_origin(inst, inst_new_world_loc, sync_sibling_origins=False)




def compute_group_obb_origin(group_obj: bpy.types.Object, mode: str) -> Optional[Vector]:
    """
    Compute target world-space origin for group_obj aligned to its local OBB.
    Returns None if the group has no children.
    """
    members = get_group_members(group_obj, recursive=True)
    if not members:
        return None

    inv_group = group_obj.matrix_world.inverted_safe()
    local_points: List[Vector] = []
    for obj in members:
        if obj.type == 'EMPTY' and is_group(obj):
            continue
        rel_mat = inv_group @ obj.matrix_world
        if obj.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'LATTICE', 'GPENCIL', 'GREASEPENCIL'}:
            for corner in obj.bound_box:
                local_points.append(rel_mat @ Vector(corner))
        else:
            local_points.append(rel_mat.translation.copy())

    if not local_points:
        return None

    min_co = Vector((
        min(p.x for p in local_points),
        min(p.y for p in local_points),
        min(p.z for p in local_points),
    ))
    max_co = Vector((
        max(p.x for p in local_points),
        max(p.y for p in local_points),
        max(p.z for p in local_points),
    ))

    if mode not in {'MIN_CORNER', 'BOTTOM_CENTER', 'CENTER'}:
        # For ACTIVE or CURSOR origin modes, do not auto-snap back to a bounding box corner
        return None
    if mode == 'MIN_CORNER':
        local_target = min_co
    elif mode == 'BOTTOM_CENTER':
        local_target = Vector(((min_co.x + max_co.x) * 0.5, (min_co.y + max_co.y) * 0.5, min_co.z))
    else:
        local_target = (min_co + max_co) * 0.5

    return group_obj.matrix_world @ local_target




def update_group_empty_size(group_obj: bpy.types.Object) -> None:
    """
    Adaptively scale the group Empty's cross-axis display size to match the group's
    bounding box so tiny objects are never dwarfed by a huge cross cursor.
    """
    if group_obj is None or not is_group(group_obj):
        return

    prefs = get_prefs()
    mode = prefs.empty_display_mode if prefs and hasattr(prefs, "empty_display_mode") else 'AUTO'

    if mode == 'HIDDEN':
        group_obj.empty_display_size = 0.0
        return
    if mode == 'FIXED':
        fixed = prefs.empty_fixed_size if prefs and hasattr(prefs, "empty_fixed_size") else 0.05
        group_obj.empty_display_size = max(0.0, fixed)
        return

    # AUTO mode: scale proportionally to group's local bounding box extent
    ratio = prefs.empty_auto_ratio if prefs and hasattr(prefs, "empty_auto_ratio") else 0.08
    members = get_group_members(group_obj, recursive=True)
    if not members:
        group_obj.empty_display_size = 0.02
        return

    inv_group = group_obj.matrix_world.inverted_safe()
    local_points: List[Vector] = []
    for obj in members:
        if obj.type == 'EMPTY' and is_group(obj):
            continue
        rel_mat = inv_group @ obj.matrix_world
        if obj.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'LATTICE', 'GPENCIL', 'GREASEPENCIL'}:
            for corner in obj.bound_box:
                local_points.append(rel_mat @ Vector(corner))
        else:
            local_points.append(rel_mat.translation.copy())

    if not local_points:
        group_obj.empty_display_size = 0.02
        return

    dx = max(p.x for p in local_points) - min(p.x for p in local_points)
    dy = max(p.y for p in local_points) - min(p.y for p in local_points)
    dz = max(p.z for p in local_points) - min(p.z for p in local_points)
    extent = max(dx, dy, dz)

    # Clamp between 0.0002m and 0.5m so neither tiny mm parts nor huge buildings look awkward
    target_size = max(0.0002, min(extent * ratio, 0.5))
    if abs(group_obj.empty_display_size - target_size) > 1e-6:
        group_obj.empty_display_size = target_size


def update_group_origin_dynamic(
    group_obj: bpy.types.Object,
    scene: bpy.types.Scene,
    threshold: float = 1e-4,
) -> bool:
    """
    Dynamically reposition group_obj's origin to match its current children's bounding box
    without moving any child in world space. Returns True if origin moved.
    """
    if group_obj is None or not is_group(group_obj) or is_locked(group_obj):
        return False
    update_group_empty_size(group_obj)
    prefs = get_prefs()
    if prefs and not prefs.auto_update_group_origin:
        return False

    mode = get_effective_origin_mode(scene)
    new_world_loc = compute_group_obb_origin(group_obj, mode)
    if new_world_loc is None:
        return False

    if (new_world_loc - group_obj.matrix_world.translation).length <= threshold:
        return False

    reposition_group_origin(group_obj, new_world_loc)
    return True


# ---------------------------------------------------------------------------
# Locking
# ---------------------------------------------------------------------------

def set_group_locked(group_obj: bpy.types.Object, locked: bool) -> None:
    """Lock or unlock a group container and its children's transform channels."""
    group_obj[PROP_LOCKED] = bool(locked)
    targets = [group_obj] + get_group_members(group_obj, recursive=True)
    for obj in targets:
        obj.lock_location = (locked, locked, locked)
        obj.lock_rotation = (locked, locked, locked)
        obj.lock_scale = (locked, locked, locked)


# ---------------------------------------------------------------------------
# Isolation / Hide Rest of Model
# ---------------------------------------------------------------------------

def _load_saved_states(scene: bpy.types.Scene) -> Dict[str, dict]:
    try:
        data = json.loads(scene.su_saved_states or "{}")
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_saved_states(scene: bpy.types.Scene, states: Dict[str, dict]) -> None:
    scene.su_saved_states = json.dumps(states)


def restore_isolation_state(scene: bpy.types.Scene) -> None:
    """Restore all objects to their exact visibility/selectability/display_type before isolation."""
    states = _load_saved_states(scene)
    if not states:
        return
    for name, info in states.items():
        obj = scene.objects.get(name)
        if obj is None:
            continue
        try:
            obj.hide_viewport = bool(info.get("hide_viewport", False))
            obj.hide_select = bool(info.get("hide_select", False))
            obj.display_type = str(info.get("display_type", 'TEXTURED'))
        except Exception:
            pass
    _save_saved_states(scene, {})


def apply_isolation_state(scene: bpy.types.Scene) -> None:
    """Apply Hide Rest / Wireframe Rest / Hide Similar Components according to current edit stack."""
    active_group = get_active_edit_group(scene)
    if active_group is None:
        restore_isolation_state(scene)
        return

    mode = scene.su_isolation_mode
    hide_similar = scene.su_hide_similar_components
    active_comp_id = get_comp_id(active_group) if is_component(active_group) else ""

    # Determine objects inside active group (editable scope)
    inside_objs: Set[bpy.types.Object] = set(get_group_members(active_group, recursive=True))
    stack_objs: Set[bpy.types.Object] = set(get_edit_stack(scene))

    # Similar component instances (and their descendants)
    similar_objs: Set[bpy.types.Object] = set()
    if hide_similar and active_comp_id:
        for inst in get_component_instances(active_comp_id, scene):
            if inst != active_group:
                similar_objs.add(inst)
                similar_objs.update(get_group_members(inst, recursive=True))

    states = _load_saved_states(scene)

    for obj in scene.objects:
        # Snapshot original state once before modifying
        if obj.name not in states:
            states[obj.name] = {
                "hide_viewport": bool(obj.hide_viewport),
                "hide_select": bool(obj.hide_select),
                "display_type": str(obj.display_type),
            }
        orig = states[obj.name]

        if obj in inside_objs:
            # Inside currently edited group: restore original visibility & display
            obj.hide_viewport = bool(orig["hide_viewport"])
            obj.hide_select = bool(orig["hide_select"])
            obj.display_type = str(orig["display_type"])
        elif obj in stack_objs:
            # Open ancestor group container itself: keep visible for hierarchy, non-selectable
            obj.hide_viewport = False
            obj.hide_select = True
            obj.display_type = str(orig["display_type"])
        elif obj in similar_objs:
            obj.hide_viewport = True
            obj.hide_select = True
        else:
            # Outside object
            if mode == 'HIDE_REST':
                obj.hide_viewport = True
                obj.hide_select = True
            elif mode == 'WIRE_REST':
                obj.hide_viewport = bool(orig["hide_viewport"])
                obj.hide_select = True
                obj.display_type = 'WIRE'
            else:
                # NONE: restore original look, keep non-selectable to prevent accidental external selection
                obj.hide_viewport = bool(orig["hide_viewport"])
                obj.hide_select = bool(orig["hide_select"])
                obj.display_type = str(orig["display_type"])

    _save_saved_states(scene, states)


# ---------------------------------------------------------------------------
# Component Synchronization & Duplication
# ---------------------------------------------------------------------------

def _clone_hierarchy(
    src_parent: bpy.types.Object,
    dst_parent: bpy.types.Object,
    linked_data: bool,
    target_collections: List[bpy.types.Collection],
    view_layer=None,
) -> List[bpy.types.Object]:
    """Recursively clone children of src_parent under dst_parent preserving exact relative transforms."""
    created: List[bpy.types.Object] = []
    src_inv = src_parent.matrix_world.inverted_safe()

    for child in list(src_parent.children):
        new_obj = child.copy()
        if child.data is not None and not linked_data:
            new_obj.data = child.data.copy()

        # Link to target collections
        for col in target_collections:
            if new_obj.name not in col.objects:
                col.objects.link(new_obj)

        # Preserve exact visibility state (eye icon hide_set, viewport hide, render hide)
        try:
            new_obj.hide_viewport = child.hide_viewport
            new_obj.hide_render = child.hide_render
            if view_layer is not None and child.name in view_layer.objects and new_obj.name in view_layer.objects:
                new_obj.hide_set(child.hide_get(view_layer=view_layer), view_layer=view_layer)
            else:
                new_obj.hide_set(child.hide_get())
        except Exception:
            pass

        # Copy SketchUp custom properties
        for key in (PROP_IS_GROUP, PROP_GROUP_TYPE, PROP_COMP_ID, PROP_LOCKED):
            if key in child:
                new_obj[key] = child[key]

        # Compute exact local transform relative to src_parent
        local_mat = src_inv @ child.matrix_world
        new_obj.parent = dst_parent
        new_obj.matrix_parent_inverse = Matrix.Identity(4)
        new_obj.matrix_basis = local_mat

        created.append(new_obj)

        if child.children:
            created.extend(
                _clone_hierarchy(child, new_obj, linked_data=linked_data, target_collections=target_collections, view_layer=view_layer)
            )

    return created


def duplicate_group_object(
    src_group: bpy.types.Object,
    context: bpy.types.Context,
    as_linked_instance: Optional[bool] = None,
) -> bpy.types.Object:
    """
    Duplicate a Group or Component container and its entire hierarchy.
    - If src_group is a Component and as_linked_instance is not False:
      keeps the same su_comp_id and links mesh/object data.
    - If src_group is a regular Group: creates an independent copy with unique data.
    """
    if as_linked_instance is None:
        as_linked_instance = is_component(src_group)

    new_group = src_group.copy()
    target_cols = list(src_group.users_collection) or [context.collection]
    for col in target_cols:
        if new_group.name not in col.objects:
            col.objects.link(new_group)

    new_group[PROP_IS_GROUP] = True
    if as_linked_instance:
        # Alt+D / Linked Instance: ensure both source and duplicate share a component ID
        comp_id = get_comp_id(src_group) or str(uuid.uuid4())
        src_group[PROP_GROUP_TYPE] = 'COMPONENT'
        src_group[PROP_COMP_ID] = comp_id
        new_group[PROP_GROUP_TYPE] = 'COMPONENT'
        new_group[PROP_COMP_ID] = comp_id
    else:
        # Shift+D / Independent Copy: standalone group with unique data
        new_group[PROP_GROUP_TYPE] = 'GROUP'
        new_group[PROP_COMP_ID] = ""
    new_group[PROP_LOCKED] = False

    # Preserve parent if inside an open group
    if src_group.parent is not None:
        parent_keep_transform(new_group, src_group.parent)
    else:
        new_group.matrix_world = src_group.matrix_world.copy()

    _clone_hierarchy(
        src_group,
        new_group,
        linked_data=as_linked_instance,
        target_collections=target_cols,
        view_layer=context.view_layer if context else None,
    )
    return new_group


def sync_component_instances(source_group: bpy.types.Object, context: bpy.types.Context) -> int:
    """
    Synchronize child hierarchy, local transforms, and linked data from source_group
    to all other unlocked instances sharing the same su_comp_id.
    Returns the number of synchronized sibling instances.
    """
    if not is_component(source_group):
        return 0
    comp_id = get_comp_id(source_group)
    if not comp_id:
        return 0

    if context and context.view_layer:
        context.view_layer.update()

    instances = get_component_instances(comp_id, scene=None)
    synced = 0

    for inst in instances:
        if inst == source_group:
            continue
        if is_locked(inst):
            continue

        target_cols = list(inst.users_collection) or [context.collection]

        # Remove existing children of target instance (keep shared data-blocks alive)
        old_children = get_group_members(inst, recursive=True)
        for old_child in reversed(old_children):
            bpy.data.objects.remove(old_child, do_unlink=True)

        # Clone updated structure from source_group with linked data
        _clone_hierarchy(
            source_group,
            inst,
            linked_data=True,
            target_collections=target_cols,
            view_layer=context.view_layer if context else None,
        )
        synced += 1

    return synced


def make_component_unique(group_obj: bpy.types.Object) -> bool:
    """
    Break instance link on group_obj and convert it back to a regular standalone Group
    (so its bounding box switches back to the normal blue group color).
    If only one sibling remains in the old instance group, also demote it to a regular Group.
    """
    if not is_component(group_obj):
        return False

    old_comp_id = get_comp_id(group_obj)
    group_obj[PROP_GROUP_TYPE] = 'GROUP'
    group_obj[PROP_COMP_ID] = ""

    for child in get_group_members(group_obj, recursive=True):
        if child.data is not None and child.data.users > 1:
            child.data = child.data.copy()

    # If only 1 sibling instance remains with old_comp_id, it is no longer instanced either
    if old_comp_id:
        remaining = get_component_instances(old_comp_id, scene=None)
        if len(remaining) == 1:
            lone = remaining[0]
            lone[PROP_GROUP_TYPE] = 'GROUP'
            lone[PROP_COMP_ID] = ""

    return True
