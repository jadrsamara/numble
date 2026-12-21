"""
Avatars: layered SVG drawn from the parts in avatar_parts. Premium parts are unlocked only by achievements.
Saved choices are option keys, or a #rrggbb colour for colour slots, so only that fixed SVG (and
validated colours) ever reaches a page.
"""
import random
import re

from django.core.exceptions import ObjectDoesNotExist
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from . import achievements
from .avatar_parts import COLOR_SLOTS, FOCUS, GROUPS, PARTS

HEX = re.compile(r"#[0-9a-fA-F]{6}")
DEFAULT = {slot: next(iter(options)) for slot, options in PARTS.items()}
# saved looks: three for everyone, then one more for each of these badges
FREE_LOOKS = 3
LOOK_BADGES = [("regular", "bronze"), ("dailies", "silver"), ("wins", "silver")]

# ready-made avatars for the card on the main page: free parts only, the rest stays default
STARTERS = [
    {"background": "sky", "skin": "tone3", "hair": "quiff", "hair_color": "brown", "eyes": "happy", "mouth": "grin", "top": "hoodie", "top_color": "orange", "glasses": "round"},
    {"background": "lilac", "skin": "tone9", "hair": "puffs", "hair_color": "black", "eyes": "lashes", "mouth": "big_smile", "top": "overalls", "top_color": "yellow", "earrings": "hoops"},
    {"background": "mint", "skin": "tone6", "hair": "long", "hair_color": "dark_brown", "eyes": "big", "eye_color": "green", "mouth": "smile", "top": "denim", "top_color": "white", "hat": "flower", "face": "blush"},
    {"background": "coral", "skin": "tone10", "hair": "locs", "hair_color": "black", "eyes": "round", "mouth": "laugh", "top": "star_tee", "top_color": "navy", "face": "goatee"},
    {"background": "lemon", "skin": "tone2", "hair": "space_buns", "hair_color": "pink", "eyes": "wink", "mouth": "grin", "top": "sweater", "top_color": "purple", "face": "freckles"},
    {"background": "teal", "skin": "tone5", "hair": "short", "hair_color": "black", "eyes": "cool", "mouth": "smirk", "top": "jacket", "top_color": "red", "face": "full_beard", "pet": "cat"},
    {"background": "peach", "skin": "tone7", "hair": "curly", "hair_color": "auburn", "eyes": "happy", "mouth": "smile", "top": "striped", "top_color": "teal", "glasses": "thick"},
    {"background": "royal", "skin": "tone1", "hair": "side_part", "hair_color": "blonde", "eyes": "round", "eye_color": "blue", "mouth": "smile", "top": "suit", "top_color": "gray", "neck": "bowtie", "pet": "penguin"},
    {"background": "rose", "skin": "tone4", "hair": "bob", "hair_color": "black", "eyes": "lashes", "mouth": "lipstick", "top": "turtleneck", "top_color": "black", "hat": "beret", "earrings": "pearls"},
    {"background": "seafoam", "skin": "tone11", "hair": "buzz", "hair_color": "black", "eyes": "happy", "mouth": "big_smile", "top": "hawaiian", "top_color": "orange", "hat": "bucket"},
    {"background": "sand", "skin": "tone3", "hair": "spiky", "hair_color": "blue", "eyes": "side", "mouth": "tongue", "top": "tshirt", "top_color": "green", "hat": "cat_ears", "pet": "frog"},
    {"background": "forest", "skin": "tone8", "hair": "ponytail", "hair_color": "dark_brown", "eyes": "big", "mouth": "grin", "top": "polo", "top_color": "sky", "hat": "cap", "earrings": "studs"},
]


def starter(number):
    """A ready-made avatar's parts, or None if there's no such one."""
    return {**DEFAULT, **STARTERS[int(number)]} if number in map(str, range(len(STARTERS))) else None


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


def randomize(earned):
    """A random look from the parts the player has unlocked; extras like hats are left off half the time."""
    parts = {}
    for slot, options in PARTS.items():
        keys = [key for key, (_, _, badge) in options.items() if not badge or badge in earned]
        parts[slot] = "none" if "none" in keys and random.random() < .5 else random.choice(keys)
    return parts


def unlocks(code):
    """The avatar parts each tier of an achievement unlocks: {tier: [(label, section, thumbnail)]}."""
    found = {}
    for slot, options in PARTS.items():
        for key, (label, _, badge) in options.items():
            if badge and badge[0] == code:
                thumb = svg({**DEFAULT, slot: key}, 56, FOCUS.get(slot, "0 0 64 64"), "avatar-thumb")
                found.setdefault(badge[1], []).append((label, slot.replace("_", " ").capitalize(), thumb))
    for family, tier in LOOK_BADGES:
        if family == code:
            found.setdefault(tier, []).append(("One more look", "Saved looks", svg(DEFAULT, 56, css="avatar-thumb")))
    return found


def is_dark(color):
    if not (isinstance(color, str) and HEX.fullmatch(color)):
        return True  # gradients and drawn backgrounds are rich and dark enough
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return .299 * r + .587 * g + .114 * b < 110


def svg(parts, size, box="0 0 64 64", css="avatar"):
    uid = f"{random.getrandbits(40):x}"  # pieces of a page can come from different servers, so a counter could repeat
    defs = []

    def art(slot):
        choice = parts.get(slot)
        if slot in COLOR_SLOTS and HEX.fullmatch(choice or ""):
            return choice
        return PARTS[slot].get(choice, PARTS[slot][DEFAULT[slot]])[1]

    def layers(slot):
        value = art(slot)
        return value if isinstance(value, tuple) else ("", value)

    def paint(slot):
        value = art(slot)
        if isinstance(value, list):  # gradient stops
            # skin is several pieces (face, ears, neck, open collars): one shade runs down the face and on through them
            span = 'gradientUnits="userSpaceOnUse" x1="0" y1="14" x2="0" y2="42"' if slot == "skin" else 'x1="0" y1="0" x2="0" y2="1"'
            defs.append(f'<linearGradient id="av{uid}{slot}" {span}>'
                        + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in value) + "</linearGradient>")
            return f"url(#av{uid}{slot})"
        return value

    def head(drawing):
        """Everything on the head gets narrower with it, so every part fits every face shape."""
        width = art("face_shape")
        return drawing if width == 1 else f'<g transform="translate({32 - 32 * width:.2f}) scale({width} 1)">{drawing}</g>'

    background = art("background")
    skin, hair, top = paint("skin"), paint("hair_color"), paint("top_color")
    hair_back, hair_front = layers("hair")
    top_back, top_front = layers("top")
    face_back, face_front = layers("face")
    body = (
        (background if str(background).startswith("<") else f'<rect width="64" height="64" fill="{paint("background")}"/>')
        + f'<g fill="__PAT__">{art("pattern")}</g>'
        + top_back
        + f'<g fill="{top}"><path d="M8 64Q8 48 32 47Q56 48 56 64Z"/>{top_front}</g>'
        + head(f'<g fill="{hair}">{hair_back}</g>')
        + f'<rect x="27" y="36" width="10" height="12" rx="3" fill="{skin}"/>'
        + head(f'<g fill="{skin}"><circle cx="19" cy="29" r="3"/><circle cx="45" cy="29" r="3"/><ellipse cx="32" cy="28" rx="13" ry="14"/></g>')
        + art("neck")
        + head(art("earrings") + f'<g fill="{hair}">{face_back}</g>'
        + f'<g fill="none" stroke="{hair}" stroke-linecap="round">{art("brows")}</g>'
        + art("eyes") + art("mouth")
        + f'<g fill="{hair}">{face_front}{hair_front}</g>'
        + art("glasses") + art("hat"))
        + art("pet"))
    body = (body.replace("__SKIN__", skin).replace("__EYE__", paint("eye_color"))
            .replace("__LIP__", "#f1b0a4" if is_dark(skin) else "#1b0f0a")
            .replace("__PAT__", "rgba(255,255,255,.3)" if is_dark(art("background")) else "rgba(0,0,0,.1)"))
    return mark_safe(f'<svg class="{css}" width="{int(size)}" height="{int(size)}" viewBox="{box}" aria-hidden="true">'
                     f'<defs>{"".join(defs)}</defs>{body}</svg>')


def of(user, size, fallback=""):
    """The player's avatar; without one, a coloured circle with their initial (`fallback` for guests, or nothing if empty)."""
    try:
        return svg(user.avatar.parts, size)
    except (AttributeError, ObjectDoesNotExist):  # a guest, or no avatar yet
        name = getattr(user, "username", "")
        if not fallback or name in ("", "Anonymous"):
            return format_html("{}", fallback)
        return format_html('<span class="nb-initial" style="width:{}px;height:{}px;font-size:{}px;background:hsl({},50%,55%)">{}</span>',
                           size, size, size * 9 // 20, sum(map(ord, name)) * 37 % 360, name[0].upper())


def looks(user, earned):
    """The player's saved looks for the editor, whether another fits, and the badges that make more room."""
    saved = [{"id": look.pk, "picture": svg(look.parts, 64)} for look in user.looks.order_by("pk")]
    locked = [achievements.badge(*badge) for badge in LOOK_BADGES if badge not in earned]
    return {"saved": saved, "room": len(saved) < FREE_LOOKS + len(LOOK_BADGES) - len(locked), "locked": locked}


def swatch(value):
    """CSS background for a colour option."""
    if isinstance(value, list):
        return "linear-gradient(" + ", ".join(f"{c} {o * 100:.0f}%" for o, c in value) + ")"
    return value


def shown(badge, earned):
    """Event items stay hidden unless earned or their event is running now."""
    if not badge or not badge[0].startswith("ev_") or badge in earned:
        return True
    from .events import current
    return any("ev_" + e["key"] == badge[0] for e in current())


def choices(earned, current, tab):
    """The editor's tabs, and every option of the open one drawn as it would look on you."""
    def option(slot, key, label, value, badge):
        picture = str(value).startswith("<")  # a drawn background: shown as a round swatch like the colours
        thumb = svg({**current, slot: key}, 60, FOCUS.get(slot, "0 0 64 64"), "avatar-thumb")
        if slot in COLOR_SLOTS:
            thumb = mark_safe(f'<svg class="av-swatch" viewBox="0 0 64 64">{value}</svg>') if picture else None
        return {"key": key, "label": label, "selected": current.get(slot, DEFAULT[slot]) == key,
                "locked": achievements.badge(*badge) if badge and badge not in earned else None,
                "css": swatch(value) if slot in COLOR_SLOTS and not picture else None, "thumb": thumb}

    def slot_choices(slot):
        chosen = current.get(slot, DEFAULT[slot])
        custom = bool(HEX.fullmatch(chosen or ""))
        return {"slot": slot, "label": slot.replace("_", " ").capitalize(), "color": slot in COLOR_SLOTS,
                "custom": chosen if custom else "#888888", "custom_selected": custom,
                "options": [option(slot, key, *o) for key, o in PARTS[slot].items() if shown(o[2], earned)]}

    tab = tab if tab in {key for key, _, _ in GROUPS} else GROUPS[0][0]
    open_slots = next(slots for key, _, slots in GROUPS if key == tab)
    return {"tabs": [{"key": key, "label": label, "open": key == tab} for key, label, _ in GROUPS],
            "slots": [slot_choices(s) for s in open_slots],
            # the other slots' choices ride along as hidden fields, so saving keeps them
            "hidden": [(s, current.get(s, DEFAULT[s])) for s in PARTS if s not in open_slots]}
