"""
Avatars: layered SVG drawn from a few named parts. Premium parts are unlocked only by achievements.
Saved parts are checked against these lists, so only the fixed SVG below ever reaches a page.
"""
import math

from django.core.exceptions import ObjectDoesNotExist
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from . import achievements


def star(cx, cy, r):
    points = [(cx + (r if i % 2 == 0 else r / 2.5) * math.sin(i * math.pi / 5),
               cy - (r if i % 2 == 0 else r / 2.5) * math.cos(i * math.pi / 5)) for i in range(10)]
    return '<polygon fill="#f1c40f" points="%s"/>' % " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


COLORS = {"blue": "#3f6fd8", "red": "#e74c3c", "green": "#27ae60", "orange": "#f39c12", "purple": "#8e44ad", "navy": "#34495e"}

# slot -> option -> (label, value, badge needed or None). The first option is the default.
PARTS = {
    "background": {
        **{name: (name.title(), color, None) for name, color in
           {"sky": "#bfe3ff", "mint": "#c8f2dc", "peach": "#ffd9c2", "lilac": "#e3d5ff", "sand": "#f3e7c9", "slate": "#cfd8dc"}.items()},
        "gold": ("Gold", "#f5c542", ("dailies", "gold")),
        "galaxy": ("Galaxy", "#1b1340", ("collector", "legendary")),
    },
    "skin": {f"tone{i}": (f"Tone {i}", c, None) for i, c in
             enumerate(["#f9dcc4", "#f1c27d", "#e0ac69", "#c68642", "#8d5524", "#5c3a21"], start=1)},
    "hair": {
        "short": ("Short", '<path d="M18 25 Q18 11 32 11 Q46 11 46 25 Q44 17 32 17 Q20 17 18 25 Z"/>', None),
        "long": ("Long", '<path d="M18 25 Q18 11 32 11 Q46 11 46 25 Q44 17 32 17 Q20 17 18 25 Z M18 25 Q15 40 20 47 L22 26 Z M46 25 Q49 40 44 47 L42 26 Z"/>', None),
        "spiky": ("Spiky", '<path d="M18 24 L20 12 L25 18 L28 9 L32 16 L36 9 L39 18 L44 12 L46 24 Q40 16 32 16 Q24 16 18 24 Z"/>', None),
        "bun": ("Bun", '<path d="M18 25 Q18 11 32 11 Q46 11 46 25 Q44 17 32 17 Q20 17 18 25 Z"/><circle cx="32" cy="9" r="6"/>', None),
        "curly": ("Curly", "".join(f'<circle cx="{x}" cy="{y}" r="6"/>' for x, y in [(20, 21), (25, 15), (32, 13), (39, 15), (44, 21)]), None),
        "bald": ("None", "", None),
    },
    "hair_color": {
        **{name: (name.title(), color, None) for name, color in
           {"black": "#2c1b10", "brown": "#6b4226", "blonde": "#e0b04a", "red": "#b5442b", "gray": "#9e9e9e", "pink": "#ff8fc8"}.items()},
        "silver": ("Silver", "#dfe6ea", ("veteran", "silver")),
        "fire": ("Fire", "#ff5a1f", ("on_fire", "silver")),
    },
    "eyes": {
        "dots": ("Dots", '<circle cx="27" cy="27" r="1.8"/><circle cx="37" cy="27" r="1.8"/>', None),
        "happy": ("Happy", '<path d="M25 28 Q27 25 29 28 M35 28 Q37 25 39 28" fill="none" stroke="#2b2b2b" stroke-width="1.5"/>', None),
        "wink": ("Wink", '<circle cx="27" cy="27" r="1.8"/><path d="M35 27 H39" stroke="#2b2b2b" stroke-width="1.5"/>', None),
        "sleepy": ("Sleepy", '<path d="M25 27 H29 M35 27 H39" stroke="#2b2b2b" stroke-width="1.5"/>', None),
        "stars": ("Stars", star(27, 27, 3) + star(37, 27, 3), ("lucky", "gold")),
    },
    "top": {
        "tshirt": ("T-shirt", "", None),
        "hoodie": ("Hoodie", '<path d="M22 47 Q32 56 42 47" fill="none" stroke="rgba(0,0,0,.25)" stroke-width="2"/>', None),
        "suit": ("Suit", '<path d="M27 46 L32 56 L37 46 Z" fill="#fff"/><path d="M31 48 H33 L34 58 L32 61 L30 58 Z" fill="#c0392b"/>', None),
        "jersey": ("Jersey", '<path d="M20 50 V64 M44 50 V64" stroke="#fff" stroke-width="3"/>', ("all_rounder", "bronze")),
        "cape": ("Cape", '<path d="M4 64 Q6 44 32 44 Q58 44 60 64 Z" fill="#c0392b"/>', ("marathon", "gold")),
        "armor": ("Armor", '<path d="M14 56 H50 M18 51 H46" stroke="#f1c40f" stroke-width="2"/>', ("unbeaten", "gold")),
    },
    "top_color": {name: (name.title(), color, None) for name, color in COLORS.items()},
    "extra": {
        "none": ("None", "", None),
        "glasses": ("Glasses", '<g fill="none" stroke="#333" stroke-width="1.5"><circle cx="27" cy="27" r="4"/><circle cx="37" cy="27" r="4"/><path d="M31 27 H33"/></g>', None),
        "cap": ("Cap", '<path d="M17 22 Q18 10 32 10 Q46 10 47 22 Z" fill="#e74c3c"/><path d="M44 21 Q54 21 57 25 L44 23 Z" fill="#c0392b"/>', None),
        "sunglasses": ("Sunglasses", '<g fill="#222"><rect x="22" y="24" width="9" height="6" rx="2"/><rect x="33" y="24" width="9" height="6" rx="2"/><rect x="30" y="25" width="4" height="1.5"/></g>', ("lightning", "bronze")),
        "headphones": ("Headphones", '<path d="M17 28 Q17 8 32 8 Q47 8 47 28" fill="none" stroke="#333" stroke-width="3"/><rect x="14" y="23" width="6" height="11" rx="2" fill="#e74c3c"/><rect x="44" y="23" width="6" height="11" rx="2" fill="#e74c3c"/>', ("quick", "silver")),
        "wizard": ("Wizard hat", '<path d="M18 17 L34 1 L46 17 Z" fill="#5b2c83"/><ellipse cx="32" cy="17" rx="16" ry="3" fill="#4a2370"/>' + star(33, 9, 2.5), ("blind_instinct", "silver")),
        "halo": ("Halo", '<ellipse cx="32" cy="7" rx="11" ry="3" fill="none" stroke="#f1c40f" stroke-width="2.5"/>', ("flawless", "silver")),
        "laurel": ("Laurel", '<path d="M19 31 Q14 16 26 10 M45 31 Q50 16 38 10" fill="none" stroke="#27ae60" stroke-width="3" stroke-dasharray="3 1.5"/>', ("on_fire", "gold")),
        "crown": ("Crown", '<path d="M20 14 L22 4 L27 10 L32 2 L37 10 L42 4 L44 14 Z" fill="#f1c40f" stroke="#c69c00"/>', ("podium", "gold")),
    },
}
DEFAULT = {slot: next(iter(options)) for slot, options in PARTS.items()}


def clean(data, earned=None):
    """The chosen parts, or None if one isn't a real option (or, given `earned`, isn't unlocked)."""
    parts = {}
    for slot, options in PARTS.items():
        choice = data.get(slot, DEFAULT[slot])
        if choice not in options:
            return None
        badge = options[choice][2]
        if earned is not None and badge and badge not in earned:
            return None
        parts[slot] = choice
    return parts


def svg(parts, size):
    def value(slot):
        options = PARTS[slot]
        return options.get(parts.get(slot), options[DEFAULT[slot]])[1]

    skin, top = value("skin"), parts.get("top")
    galaxy = parts.get("background") == "galaxy"
    return mark_safe(
        f'<svg class="avatar" width="{int(size)}" height="{int(size)}" viewBox="0 0 64 64" aria-hidden="true">'
        f'<rect width="64" height="64" fill="{value("background")}"/>'
        + ('<g fill="#fff"><circle cx="10" cy="12" r="1"/><circle cx="52" cy="9" r="1.3"/><circle cx="56" cy="36" r="1"/><circle cx="8" cy="40" r="1.2"/></g>' if galaxy else "")
        + (value("top") if top == "cape" else "")
        + f'<path d="M8 64 Q8 47 32 46 Q56 47 56 64 Z" fill="{"#b8c2cc" if top == "armor" else value("top_color")}"/>'
        + ("" if top == "cape" else value("top"))
        + f'<rect x="27" y="36" width="10" height="11" rx="3" fill="{skin}"/>'
        f'<circle cx="19" cy="28" r="3" fill="{skin}"/><circle cx="45" cy="28" r="3" fill="{skin}"/>'
        f'<ellipse cx="32" cy="27" rx="13" ry="14" fill="{skin}"/>'
        f'<g fill="{value("hair_color")}">{value("hair")}</g>'
        f'<g fill="#2b2b2b">{value("eyes")}</g>'
        '<path d="M27 34 Q32 38 37 34" fill="none" stroke="#5a3825" stroke-width="1.5" stroke-linecap="round"/>'
        f'{value("extra")}</svg>')


def of(user, size, fallback=""):
    """The player's avatar, or `fallback` (escaped) if they haven't made one."""
    try:
        return svg(user.avatar.parts, size)
    except (AttributeError, ObjectDoesNotExist):  # a guest, or no avatar yet
        return format_html("{}", fallback)


def choices(earned, current):
    """Every option per slot, with what it takes to unlock the locked ones."""
    return [{
        "slot": slot,
        "label": slot.replace("_", " ").title(),
        "options": [{
            "key": key, "label": label, "selected": current.get(slot) == key,
            "locked": achievements.badge(*badge) if badge and badge not in earned else None,
        } for key, (label, _, badge) in options.items()],
    } for slot, options in PARTS.items()]
