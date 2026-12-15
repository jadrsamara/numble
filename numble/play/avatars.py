"""
Avatars: layered SVG drawn from named parts. Premium parts are unlocked only by achievements.
Saved choices are option keys, or a #rrggbb colour for colour slots, so only the fixed SVG
below (and validated colours) ever reaches a page.
"""
import itertools
import math
import re

from django.core.exceptions import ObjectDoesNotExist
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from . import achievements

HEX = re.compile(r"#[0-9a-fA-F]{6}")
_ids = itertools.count()


def star(cx, cy, r, fill="#f1c40f"):
    points = [(cx + (r if i % 2 == 0 else r / 2.5) * math.sin(i * math.pi / 5),
               cy - (r if i % 2 == 0 else r / 2.5) * math.cos(i * math.pi / 5)) for i in range(10)]
    return f'<polygon fill="{fill}" points="%s"/>' % " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def free(colors):
    return {name: (name.replace("_", " ").title(), color, None) for name, color in colors.items()}


def line(d):
    """A dark line with a faint light halo, so it shows on every skin tone."""
    return (f'<path d="{d}" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="3.2" stroke-linecap="round"/>'
            f'<path d="{d}" fill="none" stroke="#1b0f0a" stroke-width="1.7" stroke-linecap="round"/>')


SHORT = "M18.5 26Q17 12 32 12Q47 12 45.5 26Q44 18 37 17Q31 20.5 23 18Q19.5 20 18.5 26Z"
SHADE = 'fill="#000" fill-opacity=".18"'
PET = "translate(17 52)"

# slot -> option -> (label, art, badge needed or None). The first option is the default.
# Colour slots hold a colour (or gradient stops, or background art); the rest hold SVG, either
# one string or (behind the head, in front of it).
PARTS = {
    "background": {
        **free({"sky": "#bfe3ff", "mint": "#c8f2dc", "peach": "#ffd9c2", "lilac": "#e3d5ff",
                "sand": "#f3e7c9", "slate": "#cfd8dc", "white": "#f7f7f7", "night": "#2d3446"}),
        "sunset": ("Sunset", [(0, "#ffb36b"), (.55, "#ff6f91"), (1, "#845ec2")], ("regular", "silver")),
        "gold": ("Gold", '<rect width="64" height="64" fill="#f5c542"/>' + "".join(
            f'<path d="M32 32L{32 + 60 * math.cos(math.radians(a)):.0f} {32 + 60 * math.sin(math.radians(a)):.0f}'
            f'L{32 + 60 * math.cos(math.radians(a + 12)):.0f} {32 + 60 * math.sin(math.radians(a + 12)):.0f}Z" fill="#ffe07a"/>'
            for a in range(0, 360, 30)), ("dailies", "gold")),
        "galaxy": ("Galaxy", '<rect width="64" height="64" fill="#1b1340"/><circle cx="20" cy="22" r="22" fill="#5b2c83" opacity=".5"/>'
                   '<g fill="#fff"><circle cx="10" cy="12" r="1"/><circle cx="52" cy="9" r="1.3"/><circle cx="56" cy="36" r="1"/>'
                   '<circle cx="8" cy="40" r="1.2"/><circle cx="44" cy="20" r=".7"/><circle cx="24" cy="6" r=".8"/></g>'
                   + star(50, 52, 2.5, "#fff"), ("collector", "legendary")),
    },
    "skin": free({f"tone{i}": c for i, c in enumerate(
        ["#fde7d6", "#f9dcc4", "#f1c27d", "#e0ac69", "#c68642", "#a0663a", "#8d5524", "#5c3a21"], start=1)}),
    "hair": {
        "short": ("Short", f'<path d="{SHORT}"/>', None),
        "long": ("Long", ('<path d="M16.5 28Q15 9 32 9Q49 9 47.5 28L49 52Q41 56 36 50L28 50Q23 56 15 52Z"/>',
                          '<path d="M18.5 28Q17 11 32 11Q47 11 45.5 28Q43 17 33 17.5Q26 21 18.5 28Z"/>'), None),
        "bob": ("Bob", ('<path d="M16 31Q14 9 32 9Q50 9 48 31Q48 40 44 42H20Q16 40 16 31Z"/>',
                        '<path d="M18.5 25Q18 11 32 11Q46 11 45.5 25Q39 20.5 32 20.5Q25 20.5 18.5 25Z"/>'), None),
        "curly": ("Curly", "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in
                                   [(19, 24, 5), (21, 17, 5.5), (27, 13, 6), (33, 12, 6), (39, 14, 5.5), (44, 19, 5.5), (45, 25, 4.5)]), None),
        "afro": ("Afro", ('<circle cx="32" cy="23" r="20"/>', '<path d="M19 23Q22 13 32 13Q42 13 45 23Q38 18 32 18Q26 18 19 23Z"/>'), None),
        "spiky": ("Spiky", '<path d="M18 25L19 13 24 17 26 8 31 15 35 7 38 15 43 10 44 18 46 25Q40 17 32 17Q24 17 18 25Z"/>', None),
        "bun": ("Bun", f'<path d="{SHORT}"/><circle cx="32" cy="9" r="6"/>', None),
        "ponytail": ("Ponytail", ('<path d="M43 17Q57 20 53 46Q50 34 43 29Z"/>', f'<path d="{SHORT}"/>'), None),
        "mohawk": ("Mohawk", '<path d="M28.5 21Q27 6 32 2Q37 6 35.5 21Z"/>', None),
        "buzz": ("Buzz", '<path d="M19.2 25Q19 14 32 14Q45 14 44.8 25Q41 17.5 32 17.5Q23 17.5 19.2 25Z" opacity=".8"/>', None),
        "bald": ("None", "", None),
    },
    "hair_color": {
        **free({"black": "#2c1b10", "brown": "#6b4226", "auburn": "#8d3b1f", "blonde": "#e0b04a",
                "red": "#c0392b", "gray": "#9e9e9e", "pink": "#ff8fc8", "blue": "#3f6fd8"}),
        "platinum": ("Platinum", [(0, "#ffffff"), (1, "#a5b4c3")], ("veteran", "silver")),
        "fire": ("Fire", [(0, "#ffe259"), (.5, "#ff7b00"), (1, "#d7263d")], ("on_fire", "silver")),
        "rainbow": ("Rainbow", [(0, "#ff5e5e"), (.25, "#ffc93c"), (.5, "#4cd964"), (.75, "#3fa7ff"), (1, "#a259ff")], ("all_rounder", "silver")),
    },
    "eyes": {
        "round": ("Round", '<ellipse cx="27" cy="27" rx="2.7" ry="3.1" fill="#fff"/><ellipse cx="37" cy="27" rx="2.7" ry="3.1" fill="#fff"/>'
                  '<circle cx="27.3" cy="27.6" r="1.7" fill="#1b0f0a"/><circle cx="37.3" cy="27.6" r="1.7" fill="#1b0f0a"/>', None),
        "happy": ("Happy", line("M24.5 28.5Q27 24.5 29.5 28.5M34.5 28.5Q37 24.5 39.5 28.5"), None),
        "wink": ("Wink", '<ellipse cx="27" cy="27" rx="2.7" ry="3.1" fill="#fff"/><circle cx="27.3" cy="27.6" r="1.7" fill="#1b0f0a"/>'
                 + line("M34.5 27.5Q37 29.5 39.5 27.5"), None),
        "sleepy": ("Sleepy", line("M24.5 27Q27 29.5 29.5 27M34.5 27Q37 29.5 39.5 27"), None),
        "lashes": ("Lashes", '<ellipse cx="27" cy="27.5" rx="2.6" ry="2.9" fill="#fff"/><ellipse cx="37" cy="27.5" rx="2.6" ry="2.9" fill="#fff"/>'
                   '<circle cx="27.2" cy="28" r="1.6" fill="#1b0f0a"/><circle cx="37.2" cy="28" r="1.6" fill="#1b0f0a"/>'
                   + line("M24 25.5L22.5 24M25.5 24.5L25 23M40 25.5L41.5 24M38.5 24.5L39 23"), None),
        "cool": ("Cool", line("M24.5 27.5H29.5M34.5 27.5H39.5") + '<circle cx="28" cy="28.6" r="1.1" fill="#1b0f0a"/><circle cx="38" cy="28.6" r="1.1" fill="#1b0f0a"/>', None),
        "glow": ("Glow", '<g fill="#ff3b3b"><ellipse cx="27" cy="27.5" rx="3" ry="2.4"/><ellipse cx="37" cy="27.5" rx="3" ry="2.4"/></g>'
                 '<g fill="#fff"><circle cx="26" cy="27" r=".9"/><circle cx="36" cy="27" r=".9"/></g>', ("lightning", "silver")),
        "stars": ("Stars", star(27, 27.5, 3.4) + star(37, 27.5, 3.4), ("lucky", "gold")),
    },
    "mouth": {
        "smile": ("Smile", '<path d="M27 34Q32 40 37 34Z" fill="#7a1f1f"/><path d="M28.2 34.4H35.8L35.2 35.5H28.8Z" fill="#fff"/>', None),
        "grin": ("Grin", '<path d="M25.5 33.5Q32 42 38.5 33.5Z" fill="#7a1f1f"/><path d="M26.5 33.9H37.5L36.6 35.6H27.4Z" fill="#fff"/>'
                 '<path d="M29 38.2Q32 36.5 35 38.2Q32 39.6 29 38.2Z" fill="#e8737a"/>', None),
        "soft": ("Soft", line("M28 34.5Q32 37.5 36 34.5"), None),
        "smirk": ("Smirk", line("M28 35.5Q33 36.5 36.5 33.5"), None),
        "open": ("Wow", '<ellipse cx="32" cy="35.5" rx="2.6" ry="3.2" fill="#7a1f1f"/><ellipse cx="32" cy="37" rx="1.6" ry="1.2" fill="#e8737a"/>', None),
        "tongue": ("Tongue", '<path d="M27 34Q32 38.5 37 34Z" fill="#7a1f1f"/><path d="M30.5 35.5H34.5V38.5Q32.5 40.5 30.5 38.5Z" fill="#e8737a"/>', None),
        "neutral": ("Neutral", line("M28.5 35H35.5"), None),
    },
    "face": {
        "none": ("None", "", None),
        "blush": ("Blush", ('<g fill="#ff6b81" opacity=".4"><ellipse cx="23" cy="32" rx="3" ry="1.8"/><ellipse cx="41" cy="32" rx="3" ry="1.8"/></g>', ""), None),
        "freckles": ("Freckles", ('<g fill="#7a3e1d" opacity=".55">' + "".join(
            f'<circle cx="{x}" cy="{y}" r=".7"/>' for x, y in [(22, 31), (24.5, 32.5), (23, 33.5), (42, 31), (39.5, 32.5), (41, 33.5)]) + "</g>", ""), None),
        "beard": ("Beard", ('<path d="M19 30Q19 47 32 48Q45 47 45 30Q43 40 37 39Q32 36 27 39Q21 40 19 30Z"/>', ""), None),
        "mustache": ("Mustache", ("", '<path d="M26 34Q29 31 32 33Q35 31 38 34Q35 33.3 32 34.8Q29 33.3 26 34Z"/>'), None),
        "goatee": ("Goatee", ('<path d="M28.5 38.5Q32 37 35.5 38.5Q35 43 32 44Q29 43 28.5 38.5Z"/>', ""), None),
    },
    "top": {
        "tshirt": ("T-shirt", '<path d="M26 47Q32 52 38 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>', None),
        "hoodie": ("Hoodie", '<path d="M17 51Q15 37 24 35H40Q49 37 47 51Q40 46 32 46Q24 46 17 51Z"/>'
                             f'<path d="M22.5 48Q22 40 27 38.5H37Q42 40 41.5 48Q37 45 32 45Q27 45 22.5 48Z" {SHADE}/>'
                             '<path d="M29 50V57M35 50V57" stroke="#fff" stroke-width="1.3" stroke-linecap="round"/>'
                             f'<path d="M22 64L24.5 57H39.5L42 64Z" {SHADE}/>', None),
        "sweater": ("Sweater", '<path d="M26.5 47L32 55L37.5 47Z" fill="#f4f4f4"/><path d="M26.5 47L32 55L37.5 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>'
                    '<path d="M10 60H54M10 62.5H54" stroke="#000" stroke-opacity=".12" stroke-width="1"/>', None),
        "suit": ("Suit", '<path d="M26.5 46.5L32 57L37.5 46.5Z" fill="#fff"/><path d="M31 48.5H33L34 58L32 61L30 58Z" fill="#c0392b"/>'
                 f'<path d="M26.5 46.5L32 57L27 64H22ZM37.5 46.5L32 57L37 64H42Z" {SHADE}/>', None),
        "overalls": ("Overalls", '<path d="M22 64V54H42V64Z" fill="#3b5b92"/><path d="M23 54L20.5 47.5M41 54L43.5 47.5" stroke="#3b5b92" stroke-width="3"/>'
                     '<circle cx="24" cy="56" r="1.2" fill="#f1c40f"/><circle cx="40" cy="56" r="1.2" fill="#f1c40f"/>', None),
        "jersey": ("Jersey", '<path d="M26 47Q32 51 38 47" fill="none" stroke="#fff" stroke-width="2"/><path d="M14 52L12 64M50 52L52 64" stroke="#fff" stroke-width="3"/>'
                   '<path d="M29 53H35V54.8H31.5V56.6H34.5V58.4H31.5V62H29Z" fill="#fff"/>', ("all_rounder", "bronze")),
        "cape": ("Cape", ('<path d="M3 64Q5 43 32 43Q59 43 61 64Z" fill="#c0392b"/>',
                          '<circle cx="24" cy="48.5" r="1.8" fill="#f1c40f"/><circle cx="40" cy="48.5" r="1.8" fill="#f1c40f"/>'), ("marathon", "gold")),
        "armor": ("Armor", '<path d="M8 64Q8 48 32 47Q56 48 56 64Z" fill="#aab4be"/><path d="M14 57H50M18 52H46" stroke="#f1c40f" stroke-width="2"/>'
                  '<ellipse cx="12" cy="52" rx="6" ry="4" fill="#8794a1"/><ellipse cx="52" cy="52" rx="6" ry="4" fill="#8794a1"/>', ("unbeaten", "gold")),
    },
    "top_color": {
        **free({"blue": "#3f6fd8", "red": "#e74c3c", "green": "#27ae60", "orange": "#f39c12",
                "purple": "#8e44ad", "navy": "#34495e", "black": "#222222", "white": "#eeeeee"}),
        "gold": ("Gold", [(0, "#fff1a8"), (.5, "#f5c542"), (1, "#c88a00")], ("wins", "silver")),
    },
    "glasses": {
        "none": ("None", "", None),
        "round": ("Round", '<g fill="none" stroke="#333" stroke-width="1.5"><circle cx="27" cy="27.5" r="4.2"/><circle cx="37" cy="27.5" r="4.2"/><path d="M31.2 27.5H32.8"/></g>', None),
        "square": ("Square", '<g fill="none" stroke="#333" stroke-width="1.6"><rect x="22.5" y="24" width="9" height="7" rx="1.5"/><rect x="32.5" y="24" width="9" height="7" rx="1.5"/></g>', None),
        "sunglasses": ("Shades", '<g fill="#222"><rect x="22" y="24.5" width="9.5" height="6.5" rx="2.5"/><rect x="32.5" y="24.5" width="9.5" height="6.5" rx="2.5"/><rect x="30" y="25.5" width="4" height="1.5"/></g>'
                       '<path d="M24 26H27" stroke="#fff" stroke-opacity=".5" stroke-linecap="round"/>', ("lightning", "bronze")),
        "monocle": ("Monocle", '<circle cx="37" cy="27.5" r="4.4" fill="#cfe8ff" fill-opacity=".35" stroke="#c69c00" stroke-width="1.5"/>'
                    '<path d="M41 30Q44 38 41 46" fill="none" stroke="#c69c00" stroke-width=".8"/>', ("hard_precision", "silver")),
    },
    "hat": {
        "none": ("None", "", None),
        "cap": ("Cap", '<path d="M17 22Q18 9 32 9Q46 9 47 22Z" fill="#e74c3c"/><path d="M44 21Q55 21 58 25L44 23Z" fill="#c0392b"/>', None),
        "beanie": ("Beanie", '<path d="M18 21Q18 6 32 6Q46 6 46 21Z" fill="#2c7be5"/><rect x="16.5" y="18" width="31" height="5.5" rx="2.7" fill="#1a5fc2"/><circle cx="32" cy="5" r="3.2" fill="#fff"/>', None),
        "headband": ("Headband", '<path d="M19 21Q32 13 45 21" fill="none" stroke="#e74c3c" stroke-width="3.2"/>', None),
        "bow": ("Bow", '<g fill="#ff5fa2"><path d="M40 13L34 9V17ZM40 13L46 9V17Z"/><circle cx="40" cy="13" r="2"/></g>', None),
        "headphones": ("Headphones", '<path d="M17 28Q17 8 32 8Q47 8 47 28" fill="none" stroke="#333" stroke-width="3"/><rect x="14" y="23" width="6" height="11" rx="2" fill="#e74c3c"/><rect x="44" y="23" width="6" height="11" rx="2" fill="#e74c3c"/>', ("quick", "silver")),
        "wizard": ("Wizard hat", '<path d="M18 17L34 0L46 17Z" fill="#5b2c83"/><ellipse cx="32" cy="17" rx="16" ry="3" fill="#4a2370"/>' + star(33, 9, 2.5), ("blind_instinct", "silver")),
        "halo": ("Halo", '<ellipse cx="32" cy="6" rx="11" ry="3" fill="none" stroke="#f1c40f" stroke-width="2.5"/>', ("flawless", "silver")),
        "laurel": ("Laurel", '<path d="M19 31Q14 16 26 10M45 31Q50 16 38 10" fill="none" stroke="#27ae60" stroke-width="3" stroke-dasharray="3 1.5"/>', ("on_fire", "gold")),
        "crown": ("Crown", '<path d="M20 14L22 3L27 9L32 1L37 9L42 3L44 14Z" fill="#f1c40f" stroke="#c69c00"/><circle cx="32" cy="10" r="1.6" fill="#e74c3c"/>', ("podium", "gold")),
    },
    "pet": {
        "none": ("None", "", None),
        "cat": ("Cat", f'<g transform="{PET}"><path d="M-6.5-2L-5.5-9.5L-1.5-5ZM6.5-2L5.5-9.5L1.5-5Z" fill="#e67e22"/><circle r="7" fill="#f39c12"/>'
                '<circle cx="-2.5" cy="-1" r="1.1" fill="#1b0f0a"/><circle cx="2.5" cy="-1" r="1.1" fill="#1b0f0a"/><path d="M-1 1.5H1L0 2.6Z" fill="#ff6b81"/>'
                '<path d="M-3 2.5H-8M-3 3.5L-7.5 5M3 2.5H8M3 3.5L7.5 5" stroke="#7a3e1d" stroke-width=".5"/></g>', None),
        "dog": ("Dog", f'<g transform="{PET}"><circle r="7" fill="#c8874a"/><ellipse cx="-6.5" cy="-1" rx="2.6" ry="5" fill="#7a4a24" transform="rotate(15 -6.5 -1)"/>'
                '<ellipse cx="6.5" cy="-1" rx="2.6" ry="5" fill="#7a4a24" transform="rotate(-15 6.5 -1)"/><ellipse cy="3" rx="4" ry="3" fill="#f5deb3"/>'
                '<circle cx="-2.5" cy="-2" r="1.1" fill="#1b0f0a"/><circle cx="2.5" cy="-2" r="1.1" fill="#1b0f0a"/><ellipse cy="1.6" rx="1.5" ry="1.1" fill="#1b0f0a"/></g>', None),
        "bunny": ("Bunny", f'<g transform="{PET}"><ellipse cx="-2.5" cy="-9" rx="2" ry="5.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/><ellipse cx="2.5" cy="-9" rx="2" ry="5.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/>'
                  '<ellipse cx="-2.5" cy="-9" rx=".9" ry="3.8" fill="#ffb3c6"/><ellipse cx="2.5" cy="-9" rx=".9" ry="3.8" fill="#ffb3c6"/>'
                  '<circle r="6.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/><circle cx="-2.3" cy="-1" r="1" fill="#1b0f0a"/><circle cx="2.3" cy="-1" r="1" fill="#1b0f0a"/><path d="M-1 1.5H1L0 2.5Z" fill="#ff6b81"/></g>', None),
        "bird": ("Bird", f'<g transform="{PET}"><ellipse cy="1" rx="5.5" ry="7" fill="#2ecc71"/><ellipse cx="2" cy="2.5" rx="3" ry="4.5" fill="#1e9e57"/>'
                 '<circle cx="-1.5" cy="-2.5" r="1.1" fill="#1b0f0a"/><path d="M-5-1.5L-9 0L-5 1Z" fill="#f39c12"/><path d="M-1-6Q1-10 3-6" fill="#e74c3c"/></g>', None),
        "fox": ("Fox", f'<g transform="{PET}"><path d="M-7-1L-6-10L-2-5H2L6-10L7-1Q7 7 0 8Q-7 7-7-1Z" fill="#e8742c"/><path d="M-6.5 1Q0 10 6.5 1Q3 4 0 4Q-3 4-6.5 1Z" fill="#fff"/>'
                '<circle cx="-2.5" cy="-1" r="1.1" fill="#1b0f0a"/><circle cx="2.5" cy="-1" r="1.1" fill="#1b0f0a"/><circle cy="3.5" r="1.2" fill="#1b0f0a"/></g>', ("daily_run", "silver")),
        "owl": ("Owl", f'<g transform="{PET}"><path d="M-6-6L-4-10L-2-7ZM6-6L4-10L2-7Z" fill="#6b4226"/><ellipse cy="0" rx="7" ry="8" fill="#8b5a2b"/>'
                '<circle cx="-2.8" cy="-2" r="2.8" fill="#fff"/><circle cx="2.8" cy="-2" r="2.8" fill="#fff"/><circle cx="-2.8" cy="-2" r="1.4" fill="#f1c40f"/><circle cx="2.8" cy="-2" r="1.4" fill="#f1c40f"/>'
                '<circle cx="-2.8" cy="-2" r=".7" fill="#1b0f0a"/><circle cx="2.8" cy="-2" r=".7" fill="#1b0f0a"/><path d="M-1 1H1L0 3Z" fill="#f39c12"/><ellipse cy="5" rx="3.5" ry="2.2" fill="#d9b48f"/></g>', ("blind_wins", "silver")),
        "dragon": ("Dragon", f'<g transform="{PET}"><path d="M-5-5L-7-11L-2-6ZM5-5L7-11L2-6Z" fill="#f1c40f"/><circle r="7" fill="#c0392b"/><ellipse cy="3.5" rx="4" ry="2.8" fill="#e74c3c"/>'
                   '<ellipse cx="-2.6" cy="-1.5" rx="1.4" ry="1.7" fill="#f1c40f"/><ellipse cx="2.6" cy="-1.5" rx="1.4" ry="1.7" fill="#f1c40f"/><path d="M-2.6-2.8V-.2M2.6-2.8V-.2" stroke="#1b0f0a" stroke-width=".7"/>'
                   '<circle cx="-1.3" cy="3" r=".6" fill="#7a1f1f"/><circle cx="1.3" cy="3" r=".6" fill="#7a1f1f"/><path d="M7 1Q12-2 14 2Q11 1 12 5Q10 3 7 3Z" fill="#ff9f1a"/></g>', ("wins", "gold")),
    },
}
DEFAULT = {slot: next(iter(options)) for slot, options in PARTS.items()}
COLOR_SLOTS = {"background", "skin", "hair_color", "top_color"}
# editor tabs: (key, label, slots)
GROUPS = [("hair", "Hair", ["hair", "hair_color"]), ("eyes", "Eyes", ["eyes"]), ("mouth", "Mouth", ["mouth"]),
          ("skin", "Skin", ["skin"]), ("face", "Face", ["face"]), ("clothes", "Clothes", ["top", "top_color"]),
          ("glasses", "Glasses", ["glasses"]), ("hat", "Hat", ["hat"]), ("pet", "Pet", ["pet"]),
          ("background", "Background", ["background"])]
# what each editor thumbnail zooms in on
FOCUS = {"eyes": "17 17 30 30", "mouth": "20 23 24 24", "glasses": "15 13 34 34", "face": "12 14 40 40",
         "pet": "3 36 28 28", "top": "4 30 56 34"}


def clean(data, earned=None):
    """The chosen parts, or None if one isn't a real option (or, given `earned`, isn't unlocked)."""
    parts = {}
    for slot, options in PARTS.items():
        choice = data.get(slot, DEFAULT[slot])
        if slot in COLOR_SLOTS and HEX.fullmatch(choice or ""):
            parts[slot] = choice.lower()
            continue
        if choice not in options:
            return None
        badge = options[choice][2]
        if earned is not None and badge and badge not in earned:
            return None
        parts[slot] = choice
    return parts


def layers(art):
    return art if isinstance(art, tuple) else ("", art)


def svg(parts, size, box="0 0 64 64", css="avatar"):
    uid = next(_ids)
    defs = []

    def art(slot):
        options = PARTS[slot]
        choice = parts.get(slot)
        if slot in COLOR_SLOTS and HEX.fullmatch(choice or ""):
            return choice
        return options.get(choice, options[DEFAULT[slot]])[1]

    def paint(slot):
        value = art(slot)
        if isinstance(value, list):  # gradient stops
            defs.append(f'<linearGradient id="av{uid}{slot}" x1="0" y1="0" x2="0" y2="1">'
                        + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in value) + "</linearGradient>")
            return f"url(#av{uid}{slot})"
        return value

    background = art("background")
    skin, hair, top = paint("skin"), paint("hair_color"), paint("top_color")
    hair_back, hair_front = layers(art("hair"))
    top_back, top_front = layers(art("top"))
    face_back, face_front = layers(art("face"))
    body = (
        (background if str(background).startswith("<") else f'<rect width="64" height="64" fill="{paint("background")}"/>')
        + top_back
        + f'<g fill="{top}"><path d="M8 64Q8 48 32 47Q56 48 56 64Z"/>{top_front}</g>'
        + f'<g fill="{hair}">{hair_back}</g>'
        + f'<g fill="{skin}"><rect x="27" y="36" width="10" height="12" rx="3"/><circle cx="19" cy="29" r="3"/>'
          '<circle cx="45" cy="29" r="3"/><ellipse cx="32" cy="28" rx="13" ry="14"/></g>'
        + f'<g fill="{hair}">{face_back}</g>'
        + f'<path d="M24 22.6Q27 21 30 22.6M34 22.6Q37 21 40 22.6" fill="none" stroke="{hair}" stroke-width="1.6" stroke-linecap="round"/>'
        + art("eyes") + art("mouth")
        + f'<g fill="{hair}">{face_front}{hair_front}</g>'
        + art("glasses") + art("hat") + art("pet"))
    return mark_safe(f'<svg class="{css}" width="{int(size)}" height="{int(size)}" viewBox="{box}" aria-hidden="true">'
                     f'<defs>{"".join(defs)}</defs>{body}</svg>')


def of(user, size, fallback=""):
    """The player's avatar, or `fallback` (escaped) if they haven't made one."""
    try:
        return svg(user.avatar.parts, size)
    except (AttributeError, ObjectDoesNotExist):  # a guest, or no avatar yet
        return format_html("{}", fallback)


def swatch(value):
    """CSS background for a colour option."""
    if isinstance(value, list):
        return "linear-gradient(" + ", ".join(f"{c} {o * 100:.0f}%" for o, c in value) + ")"
    return value


def choices(earned, current):
    """The editor's tabs: every option per slot, drawn as it would look, with what unlocks locked ones."""
    def option(slot, key, label, value, badge):
        picked = {**current, slot: key}
        is_art = not (slot in COLOR_SLOTS and not str(value).startswith("<"))
        return {"key": key, "label": label, "selected": current.get(slot, DEFAULT[slot]) == key,
                "locked": achievements.badge(*badge) if badge and badge not in earned else None,
                "thumb": svg(picked, 60, FOCUS.get(slot, "0 0 64 64"), "avatar-thumb") if is_art else None,
                "css": None if is_art else swatch(value)}

    def slot_choices(slot):
        chosen = current.get(slot, DEFAULT[slot])
        custom = bool(HEX.fullmatch(chosen or ""))
        return {"slot": slot, "label": slot.replace("_", " ").capitalize(), "color": slot in COLOR_SLOTS,
                "custom": chosen if custom else "#888888", "custom_selected": custom,
                "options": [option(slot, key, *o) for key, o in PARTS[slot].items()]}

    return [{"key": key, "label": label, "slots": [slot_choices(s) for s in slots]} for key, label, slots in GROUPS]
