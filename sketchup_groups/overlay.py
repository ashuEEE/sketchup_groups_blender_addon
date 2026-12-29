# SPDX-License-Identifier: GPL-3.0-or-later
"""3D Viewport GPU bounding box overlay & 2D HUD breadcrumb overlay (Blender 3.6–4.5+ safe)."""

from typing import List, Tuple

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from . import utils
from .i18n import tr

_draw_handler_3d = None
_draw_handler_2d = None

# 12 edges of a box defined by 8 corner indices
BOX_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),  # bottom face
    (4, 5), (5, 6), (6, 7), (7, 4),  # top face
    (0, 4), (1, 5), (2, 6), (3, 7),  # vertical edges
)


def _get_uniform_shader():
    try:
        return gpu.shader.from_builtin('UNIFORM_COLOR')
    except Exception:
        return gpu.shader.from_builtin('3D_UNIFORM_COLOR')


def _get_2d_uniform_shader():
    try:
        return gpu.shader.from_builtin('UNIFORM_COLOR')
    except Exception:
        return gpu.shader.from_builtin('2D_UNIFORM_COLOR')


def _set_blf_size(font_id: int, size: int) -> None:
    if bpy.app.version >= (4, 0, 0):
        blf.size(font_id, size)
    else:
        blf.size(font_id, size, 72)


def _build_solid_box_lines(corners: List[Vector]) -> List[Tuple[float, float, float]]:
    coords = []
    for i, j in BOX_EDGES:
        c1, c2 = corners[i], corners[j]
        coords.append((c1.x, c1.y, c1.z))
        coords.append((c2.x, c2.y, c2.z))
    return coords


def _build_dashed_box_lines(corners: List[Vector], dash_count: int = 10) -> List[Tuple[float, float, float]]:
    """Subdivide each box edge into dashed segments (cross-backend OpenGL/Metal/Vulkan safe)."""
    coords = []
    for i, j in BOX_EDGES:
        p0, p1 = corners[i], corners[j]
        for k in range(dash_count):
            t0 = k / dash_count
            t1 = (k + 0.55) / dash_count
            a = p0.lerp(p1, t0)
            b = p0.lerp(p1, min(t1, 1.0))
            coords.append((a.x, a.y, a.z))
            coords.append((b.x, b.y, b.z))
    return coords


def _draw_lines_3d(coords: List[Tuple[float, float, float]], color, line_width: float) -> None:
    if not coords:
        return
    shader = _get_uniform_shader()
    batch = batch_for_shader(shader, 'LINES', {"pos": coords})
    gpu.state.blend_set('ALPHA')
    gpu.state.line_width_set(line_width)
    shader.bind()
    shader.uniform_float("color", color)
    batch.draw(shader)
    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _draw_3d_overlay():
    context = bpy.context
    if context is None or context.scene is None:
        return
    scene = context.scene
    if not scene.su_show_bbox:
        return

    prefs = utils.get_prefs()
    col_group = tuple(prefs.color_group) if prefs else (0.20, 0.58, 1.0, 0.85)
    col_comp = tuple(prefs.color_component) if prefs else (0.12, 0.85, 0.72, 0.90)
    col_edit = tuple(prefs.color_active_edit) if prefs else (1.0, 0.76, 0.15, 0.95)
    col_lock = tuple(prefs.color_locked) if prefs else (0.95, 0.22, 0.22, 0.95)
    lw = prefs.bbox_line_width if prefs else 1.8

    active_edit = utils.get_active_edit_group(scene)

    # 1. Draw dashed editing box around currently open group
    if active_edit is not None and active_edit.name in scene.objects:
        corners = utils.compute_group_obb_world_corners(active_edit)
        dashed = _build_dashed_box_lines(corners, dash_count=12)
        _draw_lines_3d(dashed, col_edit, lw + 0.5)

    # 2. Draw solid OBB around selected groups
    for obj in context.selected_objects:
        if not utils.is_group(obj) or obj == active_edit:
            continue
        corners = utils.compute_group_obb_world_corners(obj)
        solid = _build_solid_box_lines(corners)
        if utils.is_locked(obj):
            color = col_lock
        elif utils.is_component(obj):
            color = col_comp
        else:
            color = col_group
        _draw_lines_3d(solid, color, lw)


def _draw_2d_hud():
    context = bpy.context
    if context is None or context.scene is None or context.region is None:
        return
    scene = context.scene
    if not scene.su_show_hud:
        return

    stack = utils.get_edit_stack(scene)
    if not stack:
        return

    region = context.region
    font_id = 0

    root_label = tr("场景根层级", "Scene Root")
    parts = [root_label]
    for grp in stack:
        tag = tr("[实例]", "[Inst]") if utils.is_component(grp) else tr("[组]", "[Grp]")
        parts.append(f"{tag} {grp.name}")

    breadcrumb = "  ›  ".join(parts)
    hint = tr("ESC / 双击空白处 退出当前组  |  Shift+ESC 返回根层级", "ESC / Double-Click Empty: Exit  |  Shift+ESC: Root")

    _set_blf_size(font_id, 14)
    w1, h1 = blf.dimensions(font_id, breadcrumb)
    _set_blf_size(font_id, 11)
    w2, h2 = blf.dimensions(font_id, hint)

    pad_x = 18
    pad_y = 10
    box_w = max(w1, w2) + pad_x * 2
    box_h = h1 + h2 + pad_y * 2 + 8

    # Position cleanly at top-center of 3D Viewport to avoid Toolbar / Text Info overlap
    x0 = (region.width - box_w) * 0.5
    y0 = region.height - 48 - box_h
    x1 = x0 + box_w
    y1 = y0 + box_h

    # Draw semi-transparent dark backdrop pill
    verts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    indices = [(0, 1, 2), (2, 3, 0)]
    shader = _get_2d_uniform_shader()
    batch = batch_for_shader(shader, 'TRIS', {"pos": verts}, indices=indices)
    gpu.state.blend_set('ALPHA')
    shader.bind()
    shader.uniform_float("color", (0.08, 0.10, 0.14, 0.86))
    batch.draw(shader)

    # Top accent bar (amber/gold for editing state)
    bar_verts = [(x0, y1 - 3), (x1, y1 - 3), (x1, y1), (x0, y1)]
    bar_batch = batch_for_shader(shader, 'TRIS', {"pos": bar_verts}, indices=indices)
    shader.uniform_float("color", (1.0, 0.76, 0.15, 0.98))
    bar_batch.draw(shader)
    gpu.state.blend_set('NONE')

    # Draw centered breadcrumb text
    _set_blf_size(font_id, 14)
    blf.color(font_id, 1.0, 0.92, 0.65, 1.0)
    blf.position(font_id, x0 + (box_w - w1) * 0.5, y1 - pad_y - h1, 0)
    blf.draw(font_id, breadcrumb)

    # Draw centered shortcut hint text
    _set_blf_size(font_id, 11)
    blf.color(font_id, 0.78, 0.82, 0.88, 0.95)
    blf.position(font_id, x0 + (box_w - w2) * 0.5, y0 + pad_y - 1, 0)
    blf.draw(font_id, hint)


def register():
    global _draw_handler_3d, _draw_handler_2d
    if _draw_handler_3d is None:
        _draw_handler_3d = bpy.types.SpaceView3D.draw_handler_add(
            _draw_3d_overlay, (), 'WINDOW', 'POST_VIEW'
        )
    if _draw_handler_2d is None:
        _draw_handler_2d = bpy.types.SpaceView3D.draw_handler_add(
            _draw_2d_hud, (), 'WINDOW', 'POST_PIXEL'
        )


def unregister():
    global _draw_handler_3d, _draw_handler_2d
    if _draw_handler_3d is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handler_3d, 'WINDOW')
        _draw_handler_3d = None
    if _draw_handler_2d is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handler_2d, 'WINDOW')
        _draw_handler_2d = None
