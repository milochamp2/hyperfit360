"""Text colours in the palette must stay readable.

`faint` once measured 2.77:1 against panel2 - well under the 4.5:1 WCAG AA
wants for small text - while dressing around 150 labels across the app. The
result was tab labels and captions that people simply could not read.

This parses the real theme file rather than a copy, so darkening a token back
below the threshold fails here instead of shipping.

No server needed: it is arithmetic over a source file.
"""
import re
from pathlib import Path

import pytest

THEME = Path(__file__).resolve().parents[2] / "frontend" / "src" / "theme.ts"

AA_SMALL_TEXT = 4.5      # WCAG 2.1 AA, text under 18pt
AA_LARGE_TEXT = 3.0      # and for large or bold text, plus UI component edges

TEXT_ON_BACKGROUNDS = [
    ("faint", "surface"), ("faint", "panel"), ("faint", "panel2"),
    ("subtle", "surface"), ("subtle", "panel"), ("subtle", "panel2"),
    ("muted", "surface"), ("muted", "panel"), ("muted", "panel2"),
    ("onSurface", "surface"), ("onSurface", "panel"),
    ("onBrand", "brand"),      # button label on the brand fill
]


def _palette() -> dict[str, str]:
    text = THEME.read_text(encoding="utf-8")
    return dict(re.findall(r'^\s*(\w+):\s*"(#[0-9A-Fa-f]{6})"', text, re.M))


def _luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    channels = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
                for c in channels]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


class TestPalette:
    def test_the_theme_file_is_readable(self):
        assert THEME.exists(), f"theme not found at {THEME}"
        assert len(_palette()) > 10

    def test_the_maths_is_right(self):
        """Anchor the formula against values with known answers."""
        assert contrast("#FFFFFF", "#000000") == pytest.approx(21.0, abs=0.01)
        assert contrast("#FFFFFF", "#FFFFFF") == pytest.approx(1.0, abs=0.01)


class TestTextContrast:
    @pytest.mark.parametrize("fg,bg", TEXT_ON_BACKGROUNDS)
    def test_text_meets_aa(self, fg, bg):
        p = _palette()
        assert fg in p, f"{fg} missing from the palette"
        assert bg in p, f"{bg} missing from the palette"
        ratio = contrast(p[fg], p[bg])
        assert ratio >= AA_SMALL_TEXT, (
            f"{fg} ({p[fg]}) on {bg} ({p[bg]}) is {ratio:.2f}:1, "
            f"under the {AA_SMALL_TEXT}:1 WCAG AA needs for small text"
        )

    def test_the_dim_hierarchy_still_reads_as_a_hierarchy(self):
        """Fixing contrast must not flatten faint, subtle and muted into one tone."""
        p = _palette()
        bg = p["surface"]
        faint, subtle, muted = (contrast(p[k], bg) for k in ("faint", "subtle", "muted"))
        assert faint < subtle < muted, (
            f"dimmest to brightest should be faint({faint:.2f}) < "
            f"subtle({subtle:.2f}) < muted({muted:.2f})"
        )


class TestStatusColours:
    @pytest.mark.parametrize("name", ["success", "warning", "error", "info", "brand"])
    def test_status_colours_are_legible_on_the_surface(self, name):
        """These carry meaning - a warning nobody can read is not a warning."""
        p = _palette()
        ratio = contrast(p[name], p["surface"])
        assert ratio >= AA_LARGE_TEXT, (
            f"{name} ({p[name]}) is {ratio:.2f}:1 on the surface, under {AA_LARGE_TEXT}:1"
        )
