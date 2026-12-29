# SPDX-License-Identifier: GPL-3.0-or-later
"""Localization utilities for SketchUp Groups for Blender."""

import bpy


def get_lang() -> str:
    """Return active language code ('ZH' or 'EN')."""
    try:
        prefs = bpy.context.preferences.addons[__package__].preferences
        if prefs.language == 'ZH':
            return 'ZH'
        if prefs.language == 'EN':
            return 'EN'
    except Exception:
        pass

    try:
        locale = bpy.app.translations.locale or ""
        if locale.lower().startswith("zh"):
            return 'ZH'
    except Exception:
        pass
    return 'ZH'


def tr(zh: str, en: str) -> str:
    """Return localized string based on addon preferences."""
    return zh if get_lang() == 'ZH' else en
