# SPDX-License-Identifier: GPL-3.0-or-later
"""Customizable keymap registry and reset helpers for SketchUp Groups."""

import bpy

# Declarative list of default keymap specifications:
# (keymap_name, space_type, idname, key_type, value, ctrl, shift, alt, props_dict, label_zh, label_en)
DEFAULT_KEYMAP_SPECS = [
    (
        'Object Mode', 'EMPTY', 'su_group.make_group',
        'G', 'PRESS', True, False, False, {},
        "创建组 (Make Group)", "Make Group",
    ),
    (
        'Object Mode', 'EMPTY', 'wm.call_menu_pie',
        'G', 'PRESS', True, True, False, {'name': 'SU_MT_pie_menu'},
        "打组饼菜单 (Pie Menu)", "Group Pie Menu",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.enter_group',
        'RET', 'PRESS', False, False, False, {},
        "进入组 (Enter Group)", "Enter Group",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.exit_group',
        'ESC', 'PRESS', False, False, False, {'to_root': False},
        "退出当前组 (Exit Group)", "Exit Group",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.exit_group',
        'ESC', 'PRESS', False, True, False, {'to_root': True},
        "一键退回根层级 (Exit to Root)", "Exit to Root",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.duplicate_move',
        'D', 'PRESS', False, True, False, {'linked': False},
        "复制整组并移动 (Shift+D)", "Duplicate Group & Move (Shift+D)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.duplicate_move',
        'D', 'PRESS', False, False, True, {'linked': True},
        "实例复制整组并移动 (Alt+D)", "Duplicate Linked Group & Move (Alt+D)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.delete_group',
        'X', 'PRESS', False, False, False, {'confirm': True},
        "删除整组及子物体 (X 确认删除)", "Delete Group & Contents (X)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.delete_group',
        'DEL', 'PRESS', False, False, False, {'confirm': False},
        "直接删除整组及子物体 (Delete)", "Delete Group & Contents (Delete)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.hide_group',
        'H', 'PRESS', False, False, False, {'unselected': False},
        "隐藏整组及子物体 (H)", "Hide Group & Contents (H)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.hide_group',
        'H', 'PRESS', False, True, False, {'unselected': True},
        "隐藏组外未选中物体 (Shift+H)", "Hide Unselected (Shift+H)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.unhide_in_group',
        'H', 'PRESS', False, False, True, {},
        "实例组内取消隐藏并同步 (Alt+H)", "Unhide in Instance Group & Sync (Alt+H)",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.explode_group',
        'E', 'PRESS', True, False, True, {'recursive': False},
        "炸开组 (Explode)", "Explode Group",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.toggle_lock',
        'L', 'PRESS', True, False, True, {},
        "锁定 / 解锁组 (Lock / Unlock)", "Lock / Unlock Group",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.make_unique',
        'U', 'PRESS', True, False, True, {},
        "设为唯一 (Make Unique)", "Make Unique",
    ),
    (
        'Object Mode', 'EMPTY', 'su_group.toggle_hide_rest',
        'H', 'PRESS', True, False, True, {},
        "切换隐藏其余模型 (Hide Rest)", "Toggle Hide Rest of Model",
    ),
    (
        '3D View', 'VIEW_3D', 'su_group.double_click',
        'LEFTMOUSE', 'DOUBLE_CLICK', False, False, False, {},
        "3D视口双击进出组 (Double-Click)", "3D View Double-Click Enter/Exit",
    ),
]

# Stores tuples of (km_addon, kmi_addon, spec)
addon_keymaps = []


def _match_props(kmi, props_dict: dict) -> bool:
    """Return True if kmi.properties matches every key/value in props_dict."""
    if not props_dict:
        return True
    if kmi.properties is None:
        return False
    for key, expected in props_dict.items():
        if not hasattr(kmi.properties, key):
            return False
        if getattr(kmi.properties, key) != expected:
            return False
    return True


def find_user_kmi(kc_user, km_name: str, idname: str, props_dict: dict):
    """Locate the editable user keymap item matching an addon spec."""
    if kc_user is None:
        return None, None
    km_user = kc_user.keymaps.get(km_name)
    if km_user is None:
        return None, None
    for kmi in km_user.keymap_items:
        if kmi.idname == idname and _match_props(kmi, props_dict):
            return km_user, kmi
    return km_user, None


def register_keymaps():
    """Register all default add-on keymaps into wm.keyconfigs.addon."""
    unregister_keymaps()
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if kc is None:
        return

    km_cache = {}
    for spec in DEFAULT_KEYMAP_SPECS:
        km_name, space_type, idname, key_type, value, ctrl, shift, alt, props_dict, _zh, _en = spec
        cache_key = (km_name, space_type)
        km = km_cache.get(cache_key)
        if km is None:
            km = kc.keymaps.new(name=km_name, space_type=space_type)
            km_cache[cache_key] = km

        kmi = km.keymap_items.new(
            idname,
            type=key_type,
            value=value,
            ctrl=ctrl,
            shift=shift,
            alt=alt,
        )
        for p_key, p_val in props_dict.items():
            if hasattr(kmi.properties, p_key):
                setattr(kmi.properties, p_key, p_val)

        addon_keymaps.append((km, kmi, spec))


def unregister_keymaps():
    """Remove all registered add-on keymaps cleanly."""
    for km, kmi, _spec in addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except Exception:
            pass
    addon_keymaps.clear()


def reset_user_keymaps():
    """Restore all SketchUp Groups shortcuts in wm.keyconfigs.user back to defaults."""
    wm = bpy.context.window_manager
    kc_user = wm.keyconfigs.user
    if kc_user is None:
        return 0

    reset_count = 0
    for spec in DEFAULT_KEYMAP_SPECS:
        km_name, _space_type, idname, key_type, value, ctrl, shift, alt, props_dict, _zh, _en = spec
        km_user, kmi_user = find_user_kmi(kc_user, km_name, idname, props_dict)
        if kmi_user is not None:
            kmi_user.type = key_type
            kmi_user.value = value
            kmi_user.ctrl = ctrl
            kmi_user.shift = shift
            kmi_user.alt = alt
            kmi_user.oskey = False
            kmi_user.active = True
            reset_count += 1
    return reset_count
