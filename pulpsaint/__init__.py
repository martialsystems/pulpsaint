# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Pulpsaint: procedural gig-poster, sticker and pixel art. No AI, no stock art."""
from .compose import Settings, VERSION as __version__
from .render import render

__all__ = ["Settings", "render", "__version__"]
