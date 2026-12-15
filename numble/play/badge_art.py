"""
Badge art: an SVG medal per tier with a drawn icon per achievement family.
Bronze is a plain disc, silver adds a notched rim and ribbon, gold a sunburst, shine and
sparkles, legendary a glowing crystal crest with laurels, mythic a winged cosmic star with an
orbit ring. Everything here is fixed markup.
"""
import itertools
import math

from django.utils.safestring import mark_safe

from .avatar_parts import PARTS

_ids = itertools.count()


def _stroke(d, width=2.2):
    return f'<path d="{d}" fill="none" stroke="currentColor" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


# 24x24 icons drawn in currentColor
ICONS = {
    "flawless": '<path d="M6 4h12l4 6-10 12L2 10z"/><path d="M2 10h20M8 4l4 6 4-6M12 22 8 10M12 22l4-12" fill="none" stroke="#000" stroke-opacity=".25"/>',
    "lucky": _stroke("M12 15q1 5 5 8", 2) + "".join(
        f'<ellipse cx="12" cy="5.8" rx="3.7" ry="4.9" transform="rotate({a} 12 10.5)"/>' for a in (45, 135, 225, 315)),
    "lightning": '<path d="M14 1 4 14h7l-2 9 11-14h-7z"/>',
    "hard_fast": _stroke("M3 18a9 9 0 0 1 18 0", 3) + _stroke("M12 18l6-8", 2.5) + '<circle cx="12" cy="18" r="2.6"/>',
    "sharpshooter": _stroke("M12 2a10 10 0 1 0 .01 0M12 6.5a5.5 5.5 0 1 0 .01 0") + '<circle cx="12" cy="12" r="2.2"/>',
    "hard_precision": '<path d="M12 1.5a7.5 7.5 0 0 0-4.3 13.6V17h8.6v-1.9A7.5 7.5 0 0 0 12 1.5z"/><rect x="8.3" y="18.3" width="7.4" height="2" rx="1"/><rect x="9.5" y="21.3" width="5" height="1.8" rx=".9"/>',
    "blind_instinct": '<circle cx="5" cy="12" r="3"/>' + _stroke("M10 6.5a7.5 7.5 0 0 1 0 11M14.5 3a12 12 0 0 1 0 18M19 1a15 15 0 0 1 0 22", 2.2),
    "vision_2d": _stroke("M12 2a10 10 0 1 0 .01 0", 2) + '<path d="M12 4.5l3 7.5h-6z"/><path d="M12 19.5 9 12h6z" opacity=".5"/>',
    "unbeaten": '<path d="M12 1 3 4.8v6.4c0 5.8 3.8 10 9 11.8 5.2-1.8 9-6 9-11.8V4.8z"/><path d="M7.5 12l3 3 6-6.5" fill="none" stroke="#000" stroke-opacity=".3" stroke-width="2.2" stroke-linecap="round"/>',
    "podium": '<path d="M8.5 11h7v11h-7zM1 15.5h7V22H1zM16 13.5h7V22h-7z"/><path d="M12 1.5l1.4 2.9 3.1.4-2.3 2.2.6 3.1-2.8-1.5-2.8 1.5.6-3.1-2.3-2.2 3.1-.4z"/>',
    "reign": '<path d="M2 18.5 1 6.5l5.5 4.5L12 3l5.5 8L23 6.5l-1 12z"/><rect x="2" y="19.8" width="20" height="2.7" rx="1"/>'
             '<circle cx="12" cy="13.5" r="2" fill="#000" fill-opacity=".3"/>',
    "perfect_month": _stroke("M4 4h16a2.5 2.5 0 0 1 2.5 2.5V20A2.5 2.5 0 0 1 20 22.5H4A2.5 2.5 0 0 1 1.5 20V6.5A2.5 2.5 0 0 1 4 4zM1.5 9h21M7 1.5v4M17 1.5v4", 2)
                     + '<path d="M12 10.5l1.6 3.2 3.5.5-2.5 2.5.6 3.5-3.2-1.7-3.2 1.7.6-3.5-2.5-2.5 3.5-.5z"/>',
    "collector":'<rect x="2" y="13" width="5" height="9" rx="1"/><rect x="9.5" y="7" width="5" height="15" rx="1"/><rect x="17" y="2" width="5" height="20" rx="1"/>',
    "popular": '<circle cx="8" cy="7" r="4"/><circle cx="17" cy="8" r="3.3"/><path d="M1 21c0-5 3-8 7-8s7 3 7 8zM14.3 13.4c.9-.4 1.8-.6 2.7-.6 3.5 0 6 2.6 6 7.2h-6.5c0-2.7-.8-4.9-2.2-6.6z"/>',
    "on_fire": '<path d="M12 1c1 4.5 6.5 6.5 6.5 13a6.5 6.5 0 0 1-13 0c0-3.3 2-5.4 3.2-6.4 0 2.2.9 3.5 2.2 3.9C10.4 7.8 11.4 4.6 12 1z"/><path d="M12 13c.6 2 3 2.8 3 5a3 3 0 0 1-6 0c0-1.5 1-2.3 1.6-2.8.3 1 .8 1.3 1.1 1.3 0-1.6 0-2.4.3-3.5z" fill="#fff" fill-opacity=".45"/>',
    "daily_run": _stroke("M4 4h16a2.5 2.5 0 0 1 2.5 2.5V20A2.5 2.5 0 0 1 20 22.5H4A2.5 2.5 0 0 1 1.5 20V6.5A2.5 2.5 0 0 1 4 4zM1.5 9h21M7 1.5v4M17 1.5v4", 2) + _stroke("M7 15.5l3 3 7-7", 2.5),
    "dailies": '<circle cx="12" cy="12" r="5.2"/>' + _stroke("M12 1v3M12 20v3M1 12h3M20 12h3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"),
    "all_rounder": _stroke("M6 2h12a4 4 0 0 1 4 4v12a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V6a4 4 0 0 1 4-4z", 2.2) + "".join(f'<circle cx="{x}" cy="{y}" r="1.9"/>' for x, y in [(7.5, 7.5), (16.5, 7.5), (12, 12), (7.5, 16.5), (16.5, 16.5)]),
    "hard_wins": '<path d="M1 21.5 9 7l4.2 6.4L16.5 9l6.5 12.5z"/><path d="M9 7l2.3 4.2-1.5-.8-1.6 1.4-1.3-1.1z" fill="#fff" fill-opacity=".6"/>',
    "blind_wins": _stroke("M1.5 12S5.5 5 12 5s10.5 7 10.5 7-4 7-10.5 7S1.5 12 1.5 12z", 2) + '<circle cx="12" cy="12" r="3.3"/>' + _stroke("M3.5 3.5l17 17", 2.6),
    "wins_2d": '<path d="M9 1.5h6V9h7.5v6H15v7.5H9V15H1.5V9H9z"/>',
    "medium_wins": _stroke("M12 4v17M6.5 22h11M3.5 7h17", 2) + '<circle cx="12" cy="3.5" r="2"/><path d="M3.5 7.5 0.5 14h6zM20.5 7.5l-3 6.5h6z"/>',
    "marathon": _stroke("M5 1.5v21", 2.2) + '<path d="M6 2.5h14.5l-3.2 5.2 3.2 5.3H6z"/>',
    "quick": _stroke("M12 5.5a8.5 8.5 0 1 0 .01 0M12 14V9.5M9.5 1.5h5M12 1.5v4M19 6.2l1.6-1.6", 2.2),
    "wins": '<path d="M6 2h12v6.5a6 6 0 0 1-12 0z"/>' + _stroke("M6 4H2.5c0 4 1.5 6.2 4.5 6.7M18 4h3.5c0 4-1.5 6.2-4.5 6.7", 2) + '<path d="M10.5 14h3v4h-3z"/><rect x="7" y="18" width="10" height="4" rx="1"/>',
    "veteran": '<path d="M2.5 3.5 12 8.8l9.5-5.3v4.3L12 13.1 2.5 7.8zM2.5 11.5 12 16.8l9.5-5.3v4.3L12 21.1l-9.5-5.3z"/>',
    "regular": _stroke("M4 4h16a2.5 2.5 0 0 1 2.5 2.5V20A2.5 2.5 0 0 1 20 22.5H4A2.5 2.5 0 0 1 1.5 20V6.5A2.5 2.5 0 0 1 4 4zM1.5 9h21M7 1.5v4M17 1.5v4", 2) + "".join(f'<circle cx="{x}" cy="{y}" r="1.4"/>' for x in (7, 12, 17) for y in (13.5, 18)),
}


def _rim(n, outer, inner, cx=32, cy=30):
    """A star-shaped rim with n points."""
    pts = []
    for i in range(2 * n):
        r = outer if i % 2 == 0 else inner
        a = i * math.pi / n
        pts.append(f"{cx + r * math.sin(a):.1f},{cy - r * math.cos(a):.1f}")
    return " ".join(pts)


def _hexagon(r, cx=32, cy=30):
    return " ".join(f"{cx + r * math.sin(i * math.pi / 3):.1f},{cy - r * math.cos(i * math.pi / 3):.1f}" for i in range(6))


def _sparkle(x, y, r, fill="#fff"):
    return f'<path d="M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}z" fill="{fill}"/>'


def _laurel(side):
    """Leaves curving up one side of the legendary crest (side: -1 left, 1 right)."""
    leaves = []
    for i in range(5):
        a = math.radians(100 + i * 19) if side < 0 else math.radians(80 - i * 19)  # from the bottom up the side
        x, y = 32 + 28 * math.cos(a), 31 + 28 * math.sin(a)
        angle = math.degrees(a) + 90 + side * 35  # leaves follow the curve, tips pointing up
        leaves.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="2" ry="4.6" transform="rotate({angle:.0f} {x:.1f} {y:.1f})"/>')
    return "".join(leaves)


def _gradient(gid, stops, vertical=True):
    end = 'x2="0" y2="1"' if vertical else 'x2="1" y2="1"'
    return (f'<linearGradient id="{gid}" x1="0" y1="0" {end}>'
            + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")


# Event badges with their own drawing instead of the emoji, in a 64x64 box around (32, 30)
MAAMOUL = ('<g stroke="#8a5526" stroke-width=".8"><circle cx="27" cy="27" r="10.5" fill="#e3b374"/><path d="M27 17.5V36.5M17.5 27H36.5M20.3 20.3 33.7 33.7M33.7 20.3 20.3 33.7" stroke-opacity=".55"/>'
           '<circle cx="27" cy="27" r="4" fill="#efc88f"/><path d="M29 41A9.5 9.5 0 0 1 48 41Z" fill="#e3b374"/><path d="M32.5 41A6 6 0 0 1 44.5 41Z" fill="#4a2412" stroke="none"/></g>'
           '<g fill="#fff"><circle cx="22" cy="23" r="1"/><circle cx="31" cy="22" r=".9"/><circle cx="24" cy="32" r=".9"/><circle cx="32" cy="30" r="1"/><circle cx="35" cy="34.5" r=".8"/><circle cx="42" cy="34" r=".8"/></g>')


def _item(slot, key, cx, cy, scale):
    """An avatar item placed in the middle of a badge; (cx, cy) is its centre on the avatar."""
    return f'<g transform="translate(32 30) scale({scale}) translate({-cx} {-cy})">{PARTS[slot][key][1]}</g>'


EVENT_ART = {"eidfitr": MAAMOUL, "newyear": _item("pet", "ev_toast", 17, 49.5, 1.75), "hanukkah": _item("pet", "ev_candle", 17, 50, 1.6),
             "eidadha": _item("pet", "ev_lamb", 17, 52, 2)}
DARK_DISC = {"newyear": "#1b1b3a", "ramadan": "#14213d", "eidadha": "#1f5a40", "winter": "#1c4468", "hanukkah": "#173f7a"}  # behind pale pictures, instead of white


def event_svg(code, tier, size, locked):
    """An event badge: a rosette in the event's colour with its picture and year."""
    from .events import EVENTS
    key = code[3:]
    _, emoji, color, *_ = EVENTS[key]
    deep = "#" + "".join(f"{int(int(color[i:i + 2], 16) * .5):02x}" for i in (1, 3, 5))
    year = "" if tier == "any" else (f'<text x="32" y="60.5" font-size="11" font-weight="bold" text-anchor="middle" font-family="sans-serif" '
                                     f'fill="#fff" stroke="{deep}" stroke-width="4" stroke-linejoin="round" paint-order="stroke">{tier}</text>')
    picture = EVENT_ART.get(key) or f'<text x="32" y="39" font-size="25" text-anchor="middle">{emoji}</text>'
    return mark_safe(f'<svg class="nb nb-event{" nb-locked" if locked else ""}" width="{int(size)}" height="{int(size)}" viewBox="0 0 64 64" aria-hidden="true">'
                     f'<path d="M21 42 15 62l7-3.5 4 5.5 6-18zM43 42l6 20-7-3.5-4 5.5-6-18z" fill="{deep}"/>'
                     f'<polygon points="{_rim(20, 29, 25.5)}" fill="{color}" stroke="{deep}" stroke-width=".8"/>'
                     f'<circle cx="32" cy="30" r="21" fill="{DARK_DISC.get(key, "#fff")}" stroke="{deep}" stroke-width="1.6"/>{picture}{year}</svg>')


def svg(code, tier, size=56, locked=False):
    if code.startswith("ev_"):
        return event_svg(code, tier, size, locked)
    n = next(_ids)
    a, b = f"nb{n}a", f"nb{n}b"
    icon = ICONS[code]
    if tier == "bronze":
        defs = _gradient(a, [(0, "#f3b583"), (.5, "#cd7f32"), (1, "#8a4b1c")], False)
        body = (f'<circle cx="32" cy="32" r="27" fill="url(#{a})" stroke="#6e3a12" stroke-width="1.5"/>'
                '<circle cx="32" cy="32" r="21.5" fill="none" stroke="#5a2e0e" stroke-opacity=".45" stroke-width="1.5"/>'
                f'<g transform="translate(20 20)" color="#5a2e0e" fill="#5a2e0e" opacity=".85">{icon}</g>')
    elif tier == "silver":
        defs = (_gradient(a, [(0, "#ffffff"), (.45, "#cfd8e3"), (1, "#7b8a9c")], False)
                + _gradient(b, [(0, "#94a3b8"), (1, "#475569")]))
        body = ('<path d="M21 44 15 63l7-3.5 4 5.5 6-18zM43 44l6 19-7-3.5-4 5.5-6-18z" fill="#2563eb"/>'
                f'<polygon points="{_rim(24, 28, 25.5)}" fill="url(#{a})" stroke="#64748b" stroke-width=".8"/>'
                f'<circle cx="32" cy="30" r="20" fill="url(#{b})"/>'
                f'<g transform="translate(20 18)" color="#fff" fill="#fff">{icon}</g>')
    elif tier == "gold":
        defs = (_gradient(a, [(0, "#fff7c2"), (.4, "#fbbf24"), (1, "#b45309")], False)
                + _gradient(b, [(0, "#f59e0b"), (1, "#92400e")]))
        body = ('<path d="M20 43 13 63l8-4 4 6 7-19zM44 43l7 20-8-4-4 6-7-19z" fill="#dc2626"/>'
                '<path d="M20 43 13 63l8-4zM44 43l7 20-8-4z" fill="#991b1b"/>'
                f'<polygon points="{_rim(16, 30, 25)}" fill="url(#{a})" stroke="#92400e" stroke-width=".8"/>'
                f'<circle cx="32" cy="30" r="20" fill="url(#{b})" stroke="#fde68a" stroke-width="1.5"/>'
                f'<g transform="translate(20 18)" color="#fff" fill="#fff">{icon}</g>'
                '<path d="M17 22a16 16 0 0 1 14-10" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="2.5" stroke-linecap="round"/>'
                + _sparkle(8, 9, 4) + _sparkle(57, 15, 3))
    elif tier == "mythic":
        defs = (_gradient(a, [(0, "#67e8f9"), (.35, "#a78bfa"), (.7, "#f472b6"), (1, "#fde68a")], False)
                + _gradient(b, [(0, "#ffffff"), (1, "#c4b5fd")])
                + f'<radialGradient id="{a}c"><stop offset="0" stop-color="#4c1d95"/><stop offset="1" stop-color="#0b0420"/></radialGradient>')
        wing = ('<path d="M17 36Q4 36 1 22Q6 27 10 27Q3 20 3 10Q9 19 14 20Q10 13 11 5Q16 16 21 20Z"/>'
                '<path d="M17 36Q8 34 5 26M14 28Q8 24 7 15M18 24Q14 18 14 11" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width=".8"/>')
        body = (f'<g fill="url(#{a})" stroke="#fff" stroke-opacity=".5" stroke-width=".5">{wing}<g transform="translate(64 0) scale(-1 1)">{wing}</g></g>'
                f'<polygon points="{_rim(8, 29, 23, cy=32)}" fill="url(#{a})" stroke="#fff" stroke-opacity=".8" stroke-width=".8"/>'
                f'<circle cx="32" cy="32" r="20" fill="url(#{a}c)" stroke="url(#{b})" stroke-width="1.6"/>'
                '<g fill="#fff"><circle cx="22" cy="24" r=".7"/><circle cx="43" cy="40" r=".6"/><circle cx="41" cy="22" r=".5"/><circle cx="23" cy="42" r=".5"/></g>'
                f'<ellipse cx="32" cy="32" rx="22" ry="6.5" fill="none" stroke="#fde68a" stroke-opacity=".75" stroke-width="1" transform="rotate(-25 32 32)"/>'
                f'<g transform="translate(20 20)" color="#fff" fill="url(#{b})">{icon}</g>'
                + _sparkle(32, 3, 4.5, "#fde68a") + _sparkle(57, 56, 3.5) + _sparkle(7, 56, 3.5) + _sparkle(52, 6, 2.5, "#67e8f9"))
    else:  # legendary
        defs = (_gradient(a, [(0, "#c084fc"), (.5, "#ec4899"), (1, "#f59e0b")], False)
                + _gradient(b, [(0, "#fef9c3"), (1, "#fbbf24")]))
        body = (f'<g fill="#fbbf24" stroke="#92400e" stroke-width=".5">{_laurel(-1)}{_laurel(1)}</g>'
                f'<polygon points="{_hexagon(26)}" fill="url(#{a})" stroke="#fff" stroke-opacity=".7" stroke-width="1.2"/>'
                f'<polygon points="{_hexagon(20)}" fill="#1e1b4b"/>'
                f'<polygon points="{_hexagon(20)}" fill="url(#{a})" opacity=".25"/>'
                f'<g transform="translate(20 18)" color="#fde68a" fill="url(#{b})">{icon}</g>'
                + _sparkle(7, 8, 4.5) + _sparkle(57, 9, 3.5) + _sparkle(55, 56, 3, "#fde68a") + _sparkle(9, 55, 2.5, "#fde68a"))
    classes = f"nb nb-{tier}" + (" nb-locked" if locked else "")
    return mark_safe(f'<svg class="{classes}" width="{int(size)}" height="{int(size)}" viewBox="0 0 64 64" aria-hidden="true">'
                     f'<defs>{defs}</defs>{body}</svg>')
