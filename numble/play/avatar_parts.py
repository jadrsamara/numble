"""
Every avatar part as fixed SVG on a 64x64 canvas. slot -> option -> (label, art, badge needed or None);
the first option of each slot is the default. Colour slots hold a colour, gradient stops (premium) or,
for backgrounds, art. Art is one string, or (behind the head, in front of it).
Placeholders filled in when drawing: __SKIN__, __EYE__ (iris), __LIP__ (mouth lines, lighter on dark
skin so they stay visible) and __PAT__ (pattern ink that suits the background).
"""
import math

INK = "#1b0f0a"
SHADE = 'fill="#000" fill-opacity=".18"'
SHORT = "M18.5 26Q17 12 32 12Q47 12 45.5 26Q44 18 37 17Q31 20.5 23 18Q19.5 20 18.5 26Z"


def star(cx, cy, r, fill="#f1c40f"):
    points = [(cx + (r if i % 2 == 0 else r / 2.5) * math.sin(i * math.pi / 5),
               cy - (r if i % 2 == 0 else r / 2.5) * math.cos(i * math.pi / 5)) for i in range(10)]
    return f'<polygon fill="{fill}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}"/>'


def heart(x, y, s, fill):
    return (f'<path transform="translate({x} {y}) scale({s})" fill="{fill}" '
            'd="M0 3C-4-.5-4-4-1.8-4.2-.8-4.3 0-3.5 0-2.6 0-3.5.8-4.3 1.8-4.2 4-4 4-.5 0 3Z"/>')


def flower(x, y, r, petals, center="#f1c40f"):
    return (f'<g fill="{petals}">' + "".join(
        f'<circle cx="{x + r * math.cos(a * math.pi / 2.5):.1f}" cy="{y + r * math.sin(a * math.pi / 2.5):.1f}" r="{r * .75:.1f}"/>'
        for a in range(5)) + f'</g><circle cx="{x}" cy="{y}" r="{r * .6:.1f}" fill="{center}"/>')


def free(colors):
    return {name: (name.replace("_", " ").capitalize(), color, None) for name, color in colors.items()}


def line(d, color=INK, width=1.8):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


def both_ears(art):
    """The same earring on both ears: drawn for the left lobe and mirrored."""
    return art + f'<g transform="translate(64 0) scale(-1 1)">{art}</g>'


def pet(art):
    return f'<g transform="translate(17 52)">{art}</g>'


def eyes(white_rx, white_ry, pupil, dy=0, dx=0, shine=True):
    """Open eyes: whites, an iris in the eye colour and a highlight."""
    out = ""
    for cx in (27, 37):
        out += (f'<ellipse cx="{cx}" cy="{27.5 + dy}" rx="{white_rx}" ry="{white_ry}" fill="#fff"/>'
                f'<circle cx="{cx + .3 + dx}" cy="{28 + dy}" r="{pupil}" fill="__EYE__"/>'
                f'<circle cx="{cx + .3 + dx}" cy="{28 + dy}" r="{pupil * .55:.2f}" fill="{INK}"/>')
        if shine:
            out += f'<circle cx="{cx - .4 + dx}" cy="{27.2 + dy}" r="{pupil * .3:.2f}" fill="#fff"/>'
    return out


def pattern_grid(step, art, offset=False):
    return "".join(art(x + (step / 2 if offset and (y // step) % 2 else 0), y)
                   for y in range(0, 72, step) for x in range(-step, 72, step))


PARTS = {
    "background": {
        **free({"sky": "#bfe3ff", "mint": "#c8f2dc", "peach": "#ffd9c2", "lilac": "#e3d5ff", "lemon": "#fff3b0",
                "rose": "#ffd1dc", "sand": "#f3e7c9", "seafoam": "#b8f2e6", "slate": "#cfd8dc", "white": "#f7f7f7",
                "coral": "#ff8a80", "teal": "#4db6ac", "royal": "#5c6bc0", "forest": "#2e7d5b",
                "night": "#2d3446", "black": "#151515"}),
        "sunset": ("Sunset", [(0, "#ffb36b"), (.55, "#ff6f91"), (1, "#845ec2")], ("regular", "silver")),
        "gold": ("Gold", '<rect width="64" height="64" fill="#f5c542"/>' + "".join(
            f'<path d="M32 32L{32 + 60 * math.cos(math.radians(a)):.0f} {32 + 60 * math.sin(math.radians(a)):.0f}'
            f'L{32 + 60 * math.cos(math.radians(a + 12)):.0f} {32 + 60 * math.sin(math.radians(a + 12)):.0f}Z" fill="#ffe07a"/>'
            for a in range(0, 360, 30)), ("dailies", "gold")),
        "galaxy": ("Galaxy", '<rect width="64" height="64" fill="#1b1340"/><circle cx="20" cy="22" r="22" fill="#5b2c83" opacity=".5"/>'
                   '<g fill="#fff"><circle cx="10" cy="12" r="1"/><circle cx="52" cy="9" r="1.3"/><circle cx="56" cy="36" r="1"/>'
                   '<circle cx="8" cy="40" r="1.2"/><circle cx="44" cy="20" r=".7"/><circle cx="24" cy="6" r=".8"/></g>'
                   + star(50, 52, 2.5, "#fff"), ("collector", "legendary")),
        "code_rain": ("Code rain", '<rect width="64" height="64" fill="#03140a"/><g font-family="monospace" font-size="5" font-weight="bold">' + "".join(
            f'<text x="{x}" y="{y}" fill="{"#d9ffd4" if (x + y) % 23 == 0 else "#2bd96b"}" opacity="{((x * 3 + y) % 6 + 1) / 7:.2f}">{(x * 7 + y * 3) % 10}</text>'
            for x in range(1, 64, 6) for y in range(5 + x % 4, 66, 6)) + "</g>", ("veteran", "gold")),
        "aurora": ("Aurora", '<rect width="64" height="64" fill="#0b1026"/>'
                   '<path d="M-4 22Q16 4 34 14T68 6V18Q50 12 34 24T-4 30Z" fill="#a259ff" opacity=".4"/>'
                   '<path d="M-4 32Q14 12 32 24T68 16V34Q50 26 32 38T-4 42Z" fill="#2ee59d" opacity=".45"/>'
                   '<g fill="#fff"><circle cx="8" cy="6" r=".8"/><circle cx="56" cy="5" r="1"/><circle cx="48" cy="44" r=".7"/><circle cx="10" cy="50" r=".9"/><circle cx="26" cy="4" r=".6"/></g>',
                   ("daily_run", "gold")),
        "moonlit": ("Moonlit", '<rect width="64" height="64" fill="#1a2350"/><circle cx="49" cy="15" r="9" fill="#fff3c4"/><circle cx="53" cy="11.5" r="8" fill="#1a2350"/>'
                    + "".join(f'<circle cx="{x}" cy="7" r="2.6" fill="#fff3c4" opacity=".9"/><circle cx="{x + d}" cy="7" r="2.6" fill="#1a2350"/>'
                              for x, d in [(6, 3.5), (13, 1.8), (20, 9), (27, -1.8)])
                    + '<g fill="#fff"><circle cx="38" cy="5" r=".7"/><circle cx="58" cy="30" r=".8"/><circle cx="6" cy="22" r=".6"/><circle cx="10" cy="44" r=".8"/></g>',
                    ("perfect_month", "gold")),
        "nebula": ("Nebula", '<rect width="64" height="64" fill="#090418"/><circle cx="14" cy="16" r="18" fill="#f472b6" opacity=".28"/>'
                   '<circle cx="50" cy="24" r="20" fill="#22d3ee" opacity=".22"/><circle cx="34" cy="8" r="12" fill="#a78bfa" opacity=".35"/>'
                   '<ellipse cx="32" cy="22" rx="34" ry="7" fill="none" stroke="#fde68a" stroke-opacity=".5" transform="rotate(-12 32 22)"/>'
                   '<g fill="#fff">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in
                                               [(6, 6, .8), (22, 30, .6), (44, 6, 1), (58, 12, .7), (56, 42, .9), (8, 40, .7), (30, 3, .5)]) + "</g>"
                   + star(52, 52, 3, "#fff") + star(10, 54, 2, "#fde68a"), ("wins", "mythic")),
    },
    "pattern": {
        "none": ("None", "", None),
        "dots": ("Dots", pattern_grid(8, lambda x, y: f'<circle cx="{x + 4}" cy="{y + 4}" r="1.2"/>', True), None),
        "polka": ("Polka", pattern_grid(16, lambda x, y: f'<circle cx="{x + 8}" cy="{y + 8}" r="3.2"/>', True), None),
        "stripes": ("Stripes", "".join(f'<path d="M{k} 0L{k + 64} 64" stroke="__PAT__" stroke-width="3.5"/>' for k in range(-64, 64, 11)), None),
        "pinstripe": ("Pinstripe", "".join(f'<rect x="{x}" width="1.2" height="64"/>' for x in range(3, 64, 6)), None),
        "checks": ("Checks", pattern_grid(8, lambda x, y: f'<rect x="{x}" y="{y}" width="8" height="8"/>' if (x // 8 + y // 8) % 2 else ""), None),
        "grid": ("Grid", "".join(f'<rect x="{v}" width=".8" height="64"/><rect y="{v}" width="64" height=".8"/>' for v in range(4, 64, 8)), None),
        "plaid": ("Plaid", "".join(f'<rect x="{v}" width="6" height="64" opacity=".6"/><rect y="{v}" width="64" height="6" opacity=".6"/>' for v in range(6, 64, 18)), None),
        "zigzag": ("Zigzag", "".join('<path d="' + "M-4 %d " % y + " ".join(f"L{x} {y + (4 if (x // 8) % 2 else 0)}" for x in range(4, 76, 8))
                                     + '" fill="none" stroke="__PAT__" stroke-width="1.8"/>' for y in range(4, 64, 12)), None),
        "waves": ("Waves", "".join(f'<path d="M-8 {y}' + "".join(f"q4 -4 8 0t8 0" for _ in range(5)) + '" fill="none" stroke="__PAT__" stroke-width="1.8"/>'
                                   for y in range(6, 66, 10)), None),
        "diamonds": ("Diamonds", pattern_grid(12, lambda x, y: f'<path d="M{x + 6} {y}l6 6-6 6-6-6z"/>', True), None),
        "triangles": ("Triangles", pattern_grid(12, lambda x, y: f'<path d="M{x} {y + 10}l6-9 6 9z"/>', True), None),
        "stars": ("Stars", "".join(star(x, y, r, "__PAT__") for x, y, r in [(8, 8, 3), (28, 5, 2), (52, 10, 3.5), (12, 30, 2.5), (54, 32, 2.5), (6, 52, 3), (58, 56, 2), (40, 4, 1.5)]), None),
        "hearts": ("Hearts", "".join(heart(x, y, s, "__PAT__") for x, y, s in [(9, 9, .9), (30, 6, .7), (53, 11, 1), (8, 34, .8), (56, 34, .7), (10, 56, .9), (56, 57, .8)]), None),
        "bubbles": ("Bubbles", "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="__PAT__" stroke-width="1.2"/>' for x, y, r in [(9, 10, 5), (24, 4, 3), (52, 9, 6), (6, 33, 3), (57, 31, 4), (12, 54, 6), (55, 56, 3.5), (38, 7, 2)]), None),
        "rays": ("Rays", "".join(f'<path d="M32 30L{32 + 60 * math.cos(math.radians(a)):.0f} {30 + 60 * math.sin(math.radians(a)):.0f}L{32 + 60 * math.cos(math.radians(a + 11)):.0f} {30 + 60 * math.sin(math.radians(a + 11)):.0f}Z"/>' for a in range(0, 360, 30)), None),
        "clouds": ("Clouds", "".join(f'<g transform="translate({x} {y}) scale({s})"><circle cx="0" cy="0" r="4"/><circle cx="5" cy="-2" r="5"/><circle cx="10" cy="0" r="4"/><rect x="0" y="-1" width="10" height="5"/></g>'
                                     for x, y, s in [(4, 10, 1), (44, 8, .9), (50, 34, .7), (2, 40, .8)]), None),
        "confetti": ("Confetti", "".join(f'<rect x="{x}" y="{y}" width="3" height="1.6" fill="{c}" transform="rotate({a} {x} {y})"/>' for x, y, a, c in [
            (6, 8, 30, "#ff6b6b"), (18, 4, -20, "#feca57"), (40, 6, 45, "#48dbfb"), (56, 12, 10, "#1dd1a1"), (10, 24, -40, "#5f27cd"),
            (54, 26, 60, "#ff9ff3"), (4, 44, 20, "#54a0ff"), (58, 46, -30, "#feca57"), (8, 60, 70, "#ff6b6b"), (50, 60, 15, "#1dd1a1"),
            (30, 2, 80, "#ff9ff3"), (24, 14, 5, "#54a0ff")]), None),
        "rainbow": ("Rainbow", "".join(f'<path d="M{2 - i * 3} 64A{30 + i * 3} {30 + i * 3} 0 0 1 {62 + i * 3} 64" fill="none" stroke="{c}" stroke-width="3" opacity=".6"/>'
                                       for i, c in enumerate(["#9b59b6", "#3498db", "#2ecc71", "#f1c40f", "#e67e22", "#e74c3c"])), None),
        "numbers": ("Numbers", "".join(f'<text x="{x}" y="{y}" font-size="{s}" font-family="monospace" font-weight="bold" transform="rotate({r} {x} {y})">{d}</text>'
                                       for x, y, s, r, d in [(3, 10, 8, 12, 7), (24, 7, 6, -10, 3), (48, 11, 9, 8, 9), (5, 33, 7, -15, 1), (52, 34, 8, 14, 4),
                                                             (2, 58, 9, 6, 8), (48, 60, 7, -12, 2), (36, 4, 5, 20, 5), (14, 20, 5, -5, 0)]), ("sharpshooter", "gold")),
        "bolts": ("Bolts", "".join(f'<path transform="translate({x} {y}) scale({s})" d="M2 0L-2 5H1L-1 10L4 3H1L3 0Z" fill="#ffd32a" fill-opacity=".85"/>'
                                   for x, y, s in [(6, 4, 1), (26, 2, .7), (52, 6, 1.1), (8, 30, .8), (55, 30, .9), (4, 52, 1), (54, 52, .8), (40, 1, .6)]), ("hard_fast", "silver")),
    },
    "skin": {
        **free({f"tone{i}": c for i, c in enumerate(
            ["#fde7d6", "#f9dcc4", "#f6cfb0", "#f1c27d", "#e0ac69", "#d29a5c", "#c68642", "#a0663a",
             "#8d5524", "#6f4325", "#5c3a21", "#3f2716"], start=1)}),
        "alien": ("Alien", [(0, "#c8ffb0"), (1, "#4caf50")], ("medium_wins", "gold")),
        "chrome": ("Chrome", [(0, "#ffffff"), (.45, "#b8c2cc"), (.55, "#8794a1"), (1, "#dfe6ec")], ("veteran", "silver")),
    },
    "face_shape": {"regular": ("Regular", 1, None), "slim": ("Slim", .87, None)},  # how wide the head is drawn
    "hair": {
        "short": ("Short", f'<path d="{SHORT}"/>', None),
        "side_part": ("Side part", '<path d="M18.5 27Q17 11 32 11Q47 11 45.5 26Q44 16 31 17Q25 18 21.5 22Q19.5 24 18.5 27Z"/>', None),
        "quiff": ("Quiff", '<path d="M19 24Q19 15 26 13Q30 5 41 8Q47 11 45 24Q44 17 38 16Q30 17 19 24Z"/>', None),
        "buzz": ("Buzz", '<path d="M19.2 25Q19 14 32 14Q45 14 44.8 25Q41 17.5 32 17.5Q23 17.5 19.2 25Z" opacity=".8"/>', None),
        "spiky": ("Spiky", '<path d="M18 25L19 13 24 17 26 8 31 15 35 7 38 15 43 10 44 18 46 25Q40 17 32 17Q24 17 18 25Z"/>', None),
        "mohawk": ("Mohawk", '<path d="M28.5 21Q27 6 32 2Q37 6 35.5 21Z"/>', None),
        "curly": ("Curly", "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in
                                   [(19, 24, 5), (21, 17, 5.5), (27, 13, 6), (33, 12, 6), (39, 14, 5.5), (44, 19, 5.5), (45, 25, 4.5)]), None),
        "afro": ("Afro", ('<circle cx="32" cy="23" r="20"/>', '<path d="M19 23Q22 13 32 13Q42 13 45 23Q38 18 32 18Q26 18 19 23Z"/>'), None),
        "puffs": ("Afro puffs", ('<circle cx="14" cy="15" r="8"/><circle cx="50" cy="15" r="8"/>',
                                 '<path d="M19 24Q19 12 32 12Q45 12 45 24Q40 17 32 17Q24 17 19 24Z"/>'), None),
        "pixie": ("Pixie", '<path d="M18.5 27Q16 11 33 10.5Q47 11 46 24Q42 16 36 16Q34 21 25 20Q21 21 18.5 27Z"/>', None),
        "bob": ("Bob", ('<path d="M16 31Q14 9 32 9Q50 9 48 31Q48 40 44 42H20Q16 40 16 31Z"/>',
                        '<path d="M18.5 25Q18 11 32 11Q46 11 45.5 25Q39 20.5 32 20.5Q25 20.5 18.5 25Z"/>'), None),
        "long": ("Long", ('<path d="M16.5 28Q15 9 32 9Q49 9 47.5 28L49 52Q41 56 36 50L28 50Q23 56 15 52Z"/>',
                          '<path d="M18.5 28Q17 11 32 11Q47 11 45.5 28Q43 17 33 17.5Q26 21 18.5 28Z"/>'), None),
        "wavy": ("Wavy", ('<path d="M16.5 28Q15 9 32 9Q49 9 47.5 28Q51 34 47 38Q51 44 47 48Q44 54 38 50H26Q20 54 17 48Q13 44 17 38Q13 34 16.5 28Z"/>',
                          '<path d="M18.5 28Q17 11 32 11Q47 11 45.5 28Q44 20 38 18Q33 22 27 19Q21 21 18.5 28Z"/>'), None),
        "braids": ("Braids", ("".join(f'<circle cx="{x}" cy="{y}" r="3.3"/>' for x in (17, 47) for y in range(30, 55, 5)),
                              '<path d="M18.5 27Q17 11 32 11Q47 11 45.5 27Q44 16 32 16.5Q20 16 18.5 27Z"/>'), None),
        "pigtails": ("Pigtails", ('<path d="M17 24Q6 30 10 46Q14 36 20 31ZM47 24Q58 30 54 46Q50 36 44 31Z"/>',
                                  '<path d="M18.5 25Q18 11 32 11Q46 11 45.5 25Q39 20.5 32 20.5Q25 20.5 18.5 25Z"/>'), None),
        "locs": ("Locs", ("".join(f'<rect x="{x}" y="18" width="3.6" height="{h}" rx="1.8"/>' for x, h in
                                  [(14, 30), (17.5, 34), (43, 34), (46.5, 30), (21, 30), (39.5, 30)]),
                          '<path d="M18.5 26Q17 11 32 11Q47 11 45.5 26Q42 18 32 18Q22 18 18.5 26Z"/>'), None),
        "bun": ("Bun", f'<path d="{SHORT}"/><circle cx="32" cy="9" r="6"/>', None),
        "space_buns": ("Space buns", f'<circle cx="21" cy="12" r="5.5"/><circle cx="43" cy="12" r="5.5"/><path d="{SHORT}"/>', None),
        "ponytail": ("Ponytail", ('<path d="M43 17Q57 20 53 46Q50 34 43 29Z"/>', f'<path d="{SHORT}"/>'), None),
        "flames": ("Flames", ('<path d="M17 28Q12 16 20 8Q20 14 24 14Q22 4 30 0Q30 8 34 9Q36 2 42 4Q40 10 44 12Q50 8 49 16Q52 22 47 28Q46 18 32 17Q20 18 17 28Z"/>'
                              '<path d="M22 17Q21 11 25 9Q25 13 28 13Q28 7 32 4Q32 10 36 11Q38 7 41 8Q40 12 43 15Q36 13 32 14Q26 14 22 17Z" fill="#fff" fill-opacity=".3"/>',
                              f'<path d="{SHORT}"/>'), ("on_fire", "gold")),
        "storm": ("Storm", ('<path d="M16 30L10 18L18 20L12 4L24 14L26 -2L32 12L38 -2L40 14L52 4L46 20L54 18L48 30Q46 16 32 16Q18 16 16 30Z"/>',
                            '<path d="M18.5 26L21 15L25 20L28 13L31 19L35 13L38 19L42 15L45.5 26Q42 18 32 18Q22 18 18.5 26Z"/>'), ("lightning", "gold")),
        "bald": ("None", "", None),
    },
    "hair_color": {
        **free({"black": "#2c1b10", "dark_brown": "#4a2c18", "brown": "#6b4226", "auburn": "#8d3b1f",
                "ginger": "#c8642a", "blonde": "#e0b04a", "light_blonde": "#f3d98b", "gray": "#9e9e9e",
                "white": "#ececec", "pink": "#ff8fc8", "purple": "#9b59b6", "blue": "#3f6fd8",
                "teal": "#1abc9c", "green": "#4caf50"}),
        "platinum": ("Platinum", [(0, "#ffffff"), (1, "#a5b4c3")], ("veteran", "silver")),
        "fire": ("Fire", [(0, "#ffe259"), (.5, "#ff7b00"), (1, "#d7263d")], ("on_fire", "silver")),
        "ocean": ("Ocean", [(0, "#7ef9ff"), (.5, "#2f80ed"), (1, "#1e3c72")], ("blind_instinct", "bronze")),
        "rainbow": ("Rainbow", [(0, "#ff5e5e"), (.25, "#ffc93c"), (.5, "#4cd964"), (.75, "#3fa7ff"), (1, "#a259ff")], ("all_rounder", "silver")),
        "galaxy": ("Galaxy", [(0, "#ff9ff3"), (.5, "#7d5fff"), (1, "#1b1340")], ("vision_2d", "gold")),
        "gold": ("Gold", [(0, "#fff1a8"), (.5, "#f5c542"), (1, "#b8860b")], ("wins", "gold")),
    },
    "brows": {  # drawn in the hair colour
        "natural": ("Natural", '<path d="M24 22.6Q27 21 30 22.6M34 22.6Q37 21 40 22.6" stroke-width="1.6"/>', None),
        "thick": ("Thick", '<path d="M23.8 22.8Q27 20.6 30.2 22.4M33.8 22.4Q37 20.6 40.2 22.8" stroke-width="2.6"/>', None),
        "thin": ("Thin", '<path d="M24 22.4Q27 21 30 22.4M34 22.4Q37 21 40 22.4" stroke-width=".9"/>', None),
        "straight": ("Straight", '<path d="M24 22.3H30M34 22.3H40" stroke-width="1.7"/>', None),
        "arched": ("Arched", '<path d="M24 23.2Q26.5 19.6 30 22.2M34 22.2Q37.5 19.6 40 23.2" stroke-width="1.5"/>', None),
        "raised": ("Raised", '<path d="M24 21.2Q27 19 30 21.2M34 21.2Q37 19 40 21.2" stroke-width="1.6"/>', None),
        "angry": ("Angry", '<path d="M24 21.4L30 23.4M34 23.4L40 21.4" stroke-width="1.9"/>', None),
        "worried": ("Worried", '<path d="M24 23.4L30 21.4M34 21.4L40 23.4" stroke-width="1.7"/>', None),
        "unibrow": ("Unibrow", '<path d="M23.5 22.6Q27 21 32 22.4Q37 21 40.5 22.6" stroke-width="2"/>', None),
        "none": ("None", "", None),
        "bolt": ("Bolt", '<path d="M23.8 22.6L26 20.8L27.2 22.4L30.2 20.8M33.8 20.8L36.8 22.4L38 20.8L40.2 22.6" stroke-width="1.5" stroke-linejoin="round"/>', ("quick", "gold")),
        "slit": ("Slit", '<path d="M23.8 22.8Q27 20.6 30.2 22.4M33.8 22.4Q37 20.6 40.2 22.8" stroke-width="2.4"/>'
                 '<path d="M36.4 20.4L35.6 23.2M38 20.6L37.2 23.4" stroke="__SKIN__" stroke-width=".8"/>', ("sharpshooter", "silver")),
    },
    "eyes": {
        "round": ("Round", eyes(2.7, 3.1, 1.7), None),
        "big": ("Big", eyes(3.3, 3.7, 2.1), None),
        "small": ("Small", eyes(2.1, 2.4, 1.3, shine=False), None),
        "dots": ("Dots", f'<circle cx="27" cy="27.5" r="1.7" fill="{INK}"/><circle cx="37" cy="27.5" r="1.7" fill="{INK}"/>', None),
        "side": ("Side look", eyes(2.7, 3.1, 1.6, dx=1.1), None),
        "up": ("Looking up", eyes(2.7, 3.1, 1.6, dy=-.9), None),
        "surprised": ("Surprised", eyes(3.4, 3.8, 1.1), None),
        "happy": ("Happy", line("M24.5 28.5Q27 24.5 29.5 28.5M34.5 28.5Q37 24.5 39.5 28.5"), None),
        "wink": ("Wink", eyes(2.7, 3.1, 1.7).split('<ellipse cx="37"')[0] + line("M34.5 27.5Q37 29.5 39.5 27.5"), None),
        "sleepy": ("Sleepy", line("M24.5 27Q27 29.5 29.5 27M34.5 27Q37 29.5 39.5 27"), None),
        "lashes": ("Lashes", eyes(2.6, 2.9, 1.6) + line("M24 25.5L22.5 24M25.5 24.5L25 23M40 25.5L41.5 24M38.5 24.5L39 23", width=1.2), None),
        "cool": ("Cool", eyes(2.7, 2.2, 1.4, dy=.6, shine=False) + line("M24 26.4H30M34 26.4H40"), None),
        "tired": ("Tired", eyes(2.6, 2.8, 1.5, dy=.4, shine=False) + f'<path d="M24.2 26.4Q27 24.6 29.8 26.4V27.8H24.2ZM34.2 26.4Q37 24.6 39.8 26.4V27.8H34.2Z" fill="__SKIN__"/>'
                  + line("M24.2 27.6H29.8M34.2 27.6H39.8", width=1.1), None),
        "angry": ("Angry", eyes(2.6, 2.9, 1.6) + f'<path d="M23.8 24.2L30.2 26.4V24ZM40.2 24.2L33.8 26.4V24Z" fill="__SKIN__"/>', None),
        "hearts": ("Hearts", heart(27, 27.5, .95, "#ff4d6d") + heart(37, 27.5, .95, "#ff4d6d"), None),
        "x": ("Knocked out", line("M25 25.5L29 29.5M29 25.5L25 29.5M35 25.5L39 29.5M39 25.5L35 29.5", width=1.6), None),
        "glow": ("Glow", '<g fill="#ff3b3b"><ellipse cx="27" cy="27.5" rx="3" ry="2.4"/><ellipse cx="37" cy="27.5" rx="3" ry="2.4"/></g>'
                 '<g fill="#fff"><circle cx="26" cy="27" r=".9"/><circle cx="36" cy="27" r=".9"/></g>', ("lightning", "silver")),
        "stars": ("Stars", star(27, 27.5, 3.4) + star(37, 27.5, 3.4), ("lucky", "gold")),
        "cyborg": ("Cyborg", eyes(2.7, 3.1, 1.7).split('<ellipse cx="37"')[0]
                   + '<path d="M31.5 22.8H42.5Q44 27.8 42.5 32.8H33Q31.5 27.8 31.5 22.8Z" fill="#8a96a3" stroke="#56606b" stroke-width=".6"/>'
                     '<circle cx="37" cy="27.8" r="3.7" fill="#ff2e2e" opacity=".25"/><circle cx="37" cy="27.8" r="2.8" fill="#2d0a0a"/>'
                     '<circle cx="37" cy="27.8" r="1.9" fill="#ff2e2e"/><circle cx="36.3" cy="27.1" r=".6" fill="#fff"/>'
                     '<g fill="#56606b"><circle cx="33" cy="24.2" r=".5"/><circle cx="41" cy="31.4" r=".5"/></g>', ("hard_precision", "gold")),
        "galaxy": ("Galaxy", "".join(f'<ellipse cx="{x}" cy="27.5" rx="3" ry="3.4" fill="#1b1340"/><circle cx="{x}" cy="27.8" r="2.1" fill="#6c3fd1"/>'
                                     f'<circle cx="{x + .3}" cy="28" r="1" fill="#ff9ff3"/><g fill="#fff"><circle cx="{x - 1.2}" cy="26.3" r=".6"/>'
                                     f'<circle cx="{x + 1.4}" cy="29.4" r=".35"/><circle cx="{x + 1.3}" cy="26" r=".25"/></g>' for x in (27, 37)), ("collector", "gold")),
    },
    "eye_color": {
        **free({"dark": "#3b2314", "brown": "#7a4a24", "hazel": "#9a7b3c", "amber": "#d08a1c", "green": "#3c9a5f",
                "blue": "#3a7bd5", "gray": "#7b8a99", "violet": "#8e5cc7"}),
        "ember": ("Ember", [(0, "#ffe259"), (1, "#ff3d00")], ("on_fire", "silver")),
        "ice": ("Ice", [(0, "#e0ffff"), (1, "#00a8d6")], ("unbeaten", "silver")),
    },
    "mouth": {
        "smile": ("Smile", '<path d="M27 34Q32 40 37 34Z" fill="#7a1f1f"/><path d="M28.2 34.4H35.8L35.2 35.5H28.8Z" fill="#fff"/>', None),
        "grin": ("Grin", '<path d="M25.5 33.5Q32 42 38.5 33.5Z" fill="#7a1f1f"/><path d="M26.5 33.9H37.5L36.6 35.6H27.4Z" fill="#fff"/>'
                 '<path d="M29 38.2Q32 36.5 35 38.2Q32 39.6 29 38.2Z" fill="#e8737a"/>', None),
        "laugh": ("Laugh", '<path d="M25 33Q32 44 39 33Z" fill="#7a1f1f"/><path d="M26 33.4H38L37.2 35H26.8Z" fill="#fff"/><ellipse cx="32" cy="39.6" rx="3.4" ry="1.6" fill="#e8737a"/>', None),
        "braces": ("Braces", '<path d="M26 33.6Q32 41 38 33.6Z" fill="#7a1f1f"/><path d="M27 34H37L36.2 36H27.8Z" fill="#fff"/>'
                   '<path d="M27.4 35H36.6" stroke="#9aa5b1" stroke-width=".7"/>', None),
        "fangs": ("Fangs", '<path d="M27 34Q32 39.5 37 34Z" fill="#7a1f1f"/><path d="M28.4 34.3L29.4 36.6L30.2 34.3ZM33.8 34.3L34.6 36.6L35.6 34.3Z" fill="#fff"/>', None),
        "soft": ("Soft", line("M28 34.5Q32 37.5 36 34.5", "__LIP__"), None),
        "big_smile": ("Wide", line("M26 34Q32 39 38 34", "__LIP__"), None),
        "smirk": ("Smirk", line("M28 35.5Q33 36.5 36.5 33.5", "__LIP__"), None),
        "neutral": ("Neutral", line("M28.5 35H35.5", "__LIP__"), None),
        "sad": ("Sad", line("M28 36.6Q32 33.4 36 36.6", "__LIP__"), None),
        "wavy": ("Nervous", line("M27.5 35.5Q29 34 30.5 35.5T33.5 35.5T36.5 35.5", "__LIP__", 1.5), None),
        "open": ("Wow", '<ellipse cx="32" cy="35.5" rx="2.6" ry="3.2" fill="#7a1f1f"/><ellipse cx="32" cy="37" rx="1.6" ry="1.2" fill="#e8737a"/>', None),
        "kiss": ("Kiss", heart(32, 35.6, .55, "#e84a5f"), None),
        "tongue": ("Tongue", '<path d="M27 34Q32 38.5 37 34Z" fill="#7a1f1f"/><path d="M30.5 35.5H34.5V38.5Q32.5 40.5 30.5 38.5Z" fill="#e8737a"/>', None),
        "lipstick": ("Lipstick", '<path d="M28 34.6Q30 33.2 32 34.2Q34 33.2 36 34.6Q32 38.6 28 34.6Z" fill="#d6304a"/>', None),
        "grill": ("Gold grill", '<path d="M25.5 33.5Q32 42 38.5 33.5Z" fill="#7a1f1f"/><path d="M26.5 33.9H37.5L36.4 36.4H27.6Z" fill="#f5c542"/>'
                  '<path d="M29.2 33.9V36.4M32 33.9V36.4M34.8 33.9V36.4" stroke="#b8860b" stroke-width=".5"/><circle cx="30.6" cy="35.1" r=".55" fill="#a5f3fc"/>',
                  ("popular", "gold")),
        "fire_breath": ("Fire breath", '<ellipse cx="32" cy="35.5" rx="2.6" ry="2.8" fill="#7a1f1f"/>'
                        '<path d="M33 35Q42 29.5 51 35.5Q47 35.5 48 38.5Q44 36.5 43 40.5Q39.5 37 33 36.6Z" fill="#ff7b00"/>'
                        '<path d="M33.5 35.6Q40 33 45.5 36.4Q41.5 36.4 40.5 38.4Q37.5 36.6 33.5 36.2Z" fill="#ffe259"/>', ("hard_fast", "gold")),
    },
    "face": {  # beards etc. are drawn in the hair colour
        "none": ("None", "", None),
        "blush": ("Blush", ('<g fill="#ff6b81" opacity=".4"><ellipse cx="23" cy="32" rx="3" ry="1.8"/><ellipse cx="41" cy="32" rx="3" ry="1.8"/></g>', ""), None),
        "freckles": ("Freckles", ('<g fill="#7a3e1d" opacity=".55">' + "".join(
            f'<circle cx="{x}" cy="{y}" r=".7"/>' for x, y in [(22, 31), (24.5, 32.5), (23, 33.5), (42, 31), (39.5, 32.5), (41, 33.5)]) + "</g>", ""), None),
        "mole": ("Beauty mark", ('<circle cx="38.5" cy="34.5" r=".8" fill="#3b2314"/>', ""), None),
        "stubble": ("Stubble", ('<g opacity=".45">' + "".join(f'<circle cx="{x}" cy="{y}" r=".45"/>' for x in range(23, 42, 2) for y in range(36, 42, 2)
                                                          if (x - 32) ** 2 / 100 + (y - 34) ** 2 / 64 < 1) + "</g>", ""), None),
        "beard": ("Beard", ('<path d="M19 30Q19 47 32 48Q45 47 45 30Q43 40 37 39Q32 36 27 39Q21 40 19 30Z"/>', ""), None),
        "full_beard": ("Full beard", ('<path d="M18.5 26Q18 50 32 51Q46 50 45.5 26Q44 38 38 39.5Q32 36.5 26 39.5Q20 38 18.5 26Z"/>', ""), None),
        "goatee": ("Goatee", ('<path d="M28.5 38.5Q32 37 35.5 38.5Q35 43 32 44Q29 43 28.5 38.5Z"/>', ""), None),
        "sideburns": ("Sideburns", ('<path d="M19 24H21.5V34Q20 33 19 30ZM45 24H42.5V34Q44 33 45 30Z"/>', ""), None),
        "mustache": ("Mustache", ("", '<path d="M26 34Q29 31 32 33Q35 31 38 34Q35 33.3 32 34.8Q29 33.3 26 34Z"/>'), None),
        "handlebar": ("Handlebar", ("", '<path d="M32 33Q28 31 25.5 33.5Q24 35 22.8 33.6Q23 36.4 26 35.2Q29 34 32 34.4Q35 34 38 35.2Q41 36.4 41.2 33.6Q40 35 38.5 33.5Q36 31 32 33Z"/>'), None),
        "hearts": ("Cheek hearts", (heart(23, 32.5, .55, "#ff4d6d") + heart(41, 32.5, .55, "#ff4d6d"), ""), None),
        "paint": ("Face paint", ('<path d="M21 30.5H26M21 32.5H26M38 30.5H43M38 32.5H43" stroke="#e74c3c" stroke-width="1.1" stroke-linecap="round"/>', ""), None),
        "bandage": ("Bandage", ('<g transform="rotate(-25 40 32)"><rect x="36" y="30.5" width="8" height="3" rx="1.2" fill="#f6c89f"/>'
                                '<rect x="38.8" y="30.5" width="2.4" height="3" fill="#e6b088"/></g>', ""), None),
        "scar": ("Scar", ('<path d="M38 19.5L41.5 26M38.6 21.6L40.4 21M39.6 23.6L41.4 23" stroke="#b5655a" stroke-width=".8" stroke-linecap="round"/>', ""), None),
        "sparkles": ("Sparkles", (star(22, 32, 1.6, "#ffd32a") + star(42, 32, 1.6, "#ffd32a") + star(24, 35, 1, "#ffd32a"), ""), None),
        "circuits": ("Neon circuits", ('<g fill="none" stroke="#00e5ff" stroke-width=".7" stroke-linecap="round" stroke-linejoin="round">'
                                       '<path d="M20.5 30H23.5L25 32H26.5M21.5 34.2H24.5M43.5 30H40.5L39 32H37.5M42.5 34.2H39.5"/></g>'
                                       '<g fill="#00e5ff"><circle cx="26.5" cy="32" r=".6"/><circle cx="37.5" cy="32" r=".6"/>'
                                       '<circle cx="24.5" cy="34.2" r=".5"/><circle cx="39.5" cy="34.2" r=".5"/></g>', ""), ("vision_2d", "silver")),
        "masquerade": ("Masquerade", ('<path d="M43 25Q48 16 53 11Q50 19 45.5 26.5Z" fill="#9b59b6"/><path d="M44 24Q50 19 55 17Q50 22 45.5 26.5Z" fill="#c39bd3"/>'
                                      '<path d="M20 26Q22 22.5 27 23.2Q31 23.6 32 25.6Q33 23.6 37 23.2Q42 22.5 44 26Q44 31 38 31.6Q34 31.6 32 29.2Q30 31.6 26 31.6Q20 31 20 26Z" '
                                      'fill="#f5c542" stroke="#b8860b" stroke-width=".5"/><g fill="#fff8d0"><circle cx="22.5" cy="27" r=".5"/><circle cx="41.5" cy="27" r=".5"/></g>', ""),
                       ("dailies", "gold")),
    },
    "top": {
        "tshirt": ("T-shirt", '<path d="M26 47Q32 52 38 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>', None),
        "vneck": ("V-neck", '<path d="M27 44V47L32 53L37 47V44Z" fill="__SKIN__"/>', None),
        "tank": ("Tank top", '<path d="M8 64Q8 49 18 48L22 64ZM56 64Q56 49 46 48L42 64Z" fill="__SKIN__"/><path d="M26 47Q32 54 38 47Z" fill="__SKIN__"/>', None),
        "striped": ("Striped", '<g fill="#fff" fill-opacity=".55"><rect x="8" y="52" width="48" height="2.5"/><rect x="8" y="57" width="48" height="2.5"/>'
                    '<rect x="8" y="62" width="48" height="2.5"/></g><path d="M26 47Q32 52 38 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>', None),
        "star_tee": ("Star tee", star(32, 56, 4.5, "#fff") + '<path d="M26 47Q32 52 38 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>', None),
        "polo": ("Polo", f'<path d="M25.5 46.5L30 52L32 47.5ZM38.5 46.5L34 52L32 47.5Z" {SHADE}/><circle cx="32" cy="53" r=".7" fill="#fff"/><circle cx="32" cy="56" r=".7" fill="#fff"/>', None),
        "turtleneck": ("Turtleneck", f'<rect x="25.5" y="40.5" width="13" height="8.5" rx="3"/><path d="M25.5 43H38.5M25.5 45.5H38.5" stroke="#000" stroke-opacity=".15"/>', None),
        "hoodie": ("Hoodie", '<path d="M17 51Q15 37 24 35H40Q49 37 47 51Q40 46 32 46Q24 46 17 51Z"/>'
                             f'<path d="M22.5 48Q22 40 27 38.5H37Q42 40 41.5 48Q37 45 32 45Q27 45 22.5 48Z" {SHADE}/>'
                             '<path d="M29 50V57M35 50V57" stroke="#fff" stroke-width="1.3" stroke-linecap="round"/>'
                             f'<path d="M22 64L24.5 57H39.5L42 64Z" {SHADE}/>', None),
        "sweater": ("Sweater", '<path d="M26.5 47L32 55L37.5 47Z" fill="#f4f4f4"/><path d="M26.5 47L32 55L37.5 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>'
                    '<path d="M10 60H54M10 62.5H54" stroke="#000" stroke-opacity=".12" stroke-width="1"/>', None),
        "vest": ("Vest", '<path d="M8 64Q8 49 24 47.5L32 60L40 47.5Q56 49 56 64Z" fill="#2f3640"/><circle cx="32" cy="62" r=".8" fill="#ddd"/>', None),
        "jacket": ("Jacket", '<path d="M8 64Q8 48 26 47L30 64ZM56 64Q56 48 38 47L34 64Z" fill="#2d3436"/><path d="M26 47L29.5 54L27 56ZM38 47L34.5 54L37 56Z" fill="#1e2324"/>', None),
        "denim": ("Denim jacket", '<path d="M8 64Q8 48 26 47L29 64ZM56 64Q56 48 38 47L35 64Z" fill="#4a6fa5"/>'
                  '<path d="M14 56H24M40 56H50" stroke="#e1b12c" stroke-width=".6" stroke-dasharray="1 1"/><path d="M26 47L29 53L27 54.5ZM38 47L35 53L37 54.5Z" fill="#3b5b8a"/>', None),
        "labcoat": ("Lab coat", '<path d="M8 64Q8 48 26 47L30 64ZM56 64Q56 48 38 47L34 64Z" fill="#f5f6fa"/><path d="M26 47L29.5 54L27 56ZM38 47L34.5 54L37 56Z" fill="#dcdde1"/>'
                    '<rect x="42" y="56" width="6" height="1.5" fill="#3f6fd8"/>', None),
        "suit": ("Suit", '<path d="M26.5 46.5L32 57L37.5 46.5Z" fill="#fff"/><path d="M31 48.5H33L34 58L32 61L30 58Z" fill="#c0392b"/>'
                 f'<path d="M26.5 46.5L32 57L27 64H22ZM37.5 46.5L32 57L37 64H42Z" {SHADE}/>', None),
        "overalls": ("Overalls", '<path d="M22 64V54H42V64Z" fill="#3b5b92"/><path d="M23 54L20.5 47.5M41 54L43.5 47.5" stroke="#3b5b92" stroke-width="3"/>'
                     '<circle cx="24" cy="56" r="1.2" fill="#f1c40f"/><circle cx="40" cy="56" r="1.2" fill="#f1c40f"/>', None),
        "kimono": ("Kimono", '<path d="M25 47L39 64M39 47L30 58" stroke="#fff" stroke-width="2.4" fill="none"/><rect x="8" y="58" width="48" height="3" fill="#c0392b"/>', None),
        "hawaiian": ("Hawaiian", flower(16, 56, 2.2, "#fff", "#f1c40f") + flower(44, 58, 2.2, "#fff", "#f1c40f") + flower(30, 61, 1.8, "#ffd1dc", "#f1c40f")
                     + f'<path d="M26 47L31 53L32 48ZM38 47L33 53L32 48Z" {SHADE}/>', None),
        "jersey": ("Jersey", '<path d="M26 47Q32 51 38 47" fill="none" stroke="#fff" stroke-width="2"/><path d="M14 52L12 64M50 52L52 64" stroke="#fff" stroke-width="3"/>'
                   '<path d="M29 53H35V54.8H31.5V56.6H34.5V58.4H31.5V62H29Z" fill="#fff"/>', ("all_rounder", "bronze")),
        "cape": ("Cape", ('<path d="M3 64Q5 43 32 43Q59 43 61 64Z" fill="#c0392b"/>',
                          '<circle cx="24" cy="48.5" r="1.8" fill="#f1c40f"/><circle cx="40" cy="48.5" r="1.8" fill="#f1c40f"/>'), ("marathon", "gold")),
        "armor": ("Armor", '<path d="M8 64Q8 48 32 47Q56 48 56 64Z" fill="#aab4be"/><path d="M14 57H50M18 52H46" stroke="#f1c40f" stroke-width="2"/>'
                  '<ellipse cx="12" cy="52" rx="6" ry="4" fill="#8794a1"/><ellipse cx="52" cy="52" rx="6" ry="4" fill="#8794a1"/>', ("unbeaten", "gold")),
        "astronaut": ("Space suit", '<path d="M8 64Q8 48 32 47Q56 48 56 64Z" fill="#eef1f5"/><path d="M23.5 46Q32 51 40.5 46L41.5 49.5Q32 55.5 22.5 49.5Z" fill="#c8ced6"/>'
                      '<rect x="26" y="54" width="12" height="7" rx="1.5" fill="#56606b"/><circle cx="29" cy="57.5" r="1" fill="#ff4d4d"/>'
                      '<circle cx="32" cy="57.5" r="1" fill="#2ecc71"/><circle cx="35" cy="57.5" r="1" fill="#3fa7ff"/>'
                      '<rect x="12" y="55" width="7" height="4.5" rx=".8" fill="#3f6fd8"/><path d="M13 57.2H18" stroke="#fff" stroke-width=".8"/>'
                      '<circle cx="48.5" cy="57" r="3" fill="#e74c3c"/>' + star(48.5, 57, 1.6, "#fff"), ("wins_2d", "gold")),
        "wings": ("Mythic wings", ('<g fill="#f5f3ff" stroke="#a78bfa" stroke-width=".7">'
                                   '<path d="M21 50Q4 53 0 36Q6 40 10 40Q1 31 2 21Q9 31 14 32Q8 23 10 14Q17 27 25 36Z"/>'
                                   '<path d="M43 50Q60 53 64 36Q58 40 54 40Q63 31 62 21Q55 31 50 32Q56 23 54 14Q47 27 39 36Z"/></g>'
                                   '<path d="M10 40Q4 34 3 25M14 32Q9 26 9 18M54 40Q60 34 61 25M50 32Q55 26 55 18" fill="none" stroke="#67e8f9" stroke-width=".7"/>',
                                   '<path d="M26 47Q32 52 38 47" fill="none" stroke="#000" stroke-opacity=".2" stroke-width="1.5"/>' + star(32, 57, 3, "#fde68a")),
                  ("unbeaten", "mythic")),
        "royal": ("Royal robe", '<path d="M8 64Q8 48 32 47Q56 48 56 64Z" fill="#8e1b3a"/><path d="M30 50L32 64L34 50Z" fill="#000" fill-opacity=".2"/>'
                  '<path d="M16 51Q32 60 48 51L49.5 56Q32 66 14.5 56Z" fill="#fff"/>'
                  '<g fill="#222">' + "".join(f'<path d="M{x} {y}l.6 1.4-.6-.4-.6.4z"/>' for x, y in [(19, 54.5), (24, 57), (29, 58.5), (35, 58.5), (40, 57), (45, 54.5)]) + "</g>"
                  '<circle cx="32" cy="59.5" r="2" fill="#f5c542" stroke="#b8860b" stroke-width=".4"/><circle cx="32" cy="59.5" r=".8" fill="#c0392b"/>', ("veteran", "gold")),
    },
    "top_color": {
        **free({"blue": "#3f6fd8", "sky": "#5dade2", "red": "#e74c3c", "maroon": "#8e2c3a", "pink": "#f48fb1",
                "orange": "#f39c12", "yellow": "#f4d03f", "green": "#27ae60", "olive": "#7d8a3a", "teal": "#16a085",
                "purple": "#8e44ad", "lavender": "#b39ddb", "navy": "#34495e", "brown": "#8d6e63",
                "gray": "#95a5a6", "black": "#222222", "white": "#eeeeee"}),
        "gold": ("Gold", [(0, "#fff1a8"), (.5, "#f5c542"), (1, "#c88a00")], ("wins", "silver")),
        "holo": ("Holo", [(0, "#a1ffce"), (.5, "#faffd1"), (1, "#c4a1ff")], ("sharpshooter", "silver")),
        "neon": ("Neon", [(0, "#00f5a0"), (1, "#00b3f5")], ("quick", "gold")),
        "sunset": ("Sunset", [(0, "#ffb36b"), (.5, "#ff6f91"), (1, "#845ec2")], ("regular", "gold")),
    },
    "neck": {
        "none": ("None", "", None),
        "chain": ("Gold chain", line("M26.5 44.5Q32 51 37.5 44.5", "#f1c40f", 1.1), None),
        "silver_chain": ("Silver chain", line("M26.5 44.5Q32 51 37.5 44.5", "#cfd8dc", 1.1), None),
        "pearls": ("Pearls", "".join(f'<circle cx="{32 + 5.5 * math.sin(a / 10)}" cy="{44 + 4.6 * math.cos(a / 10)}" r=".95" fill="#fdfdf5" stroke="#d9d4c7" stroke-width=".3"/>'
                                     for a in range(-15, 16, 3)), None),
        "pendant": ("Heart pendant", line("M27 44.5Q32 49.5 37 44.5", "#f1c40f", .8) + heart(32, 49.8, .45, "#e84a5f"), None),
        "choker": ("Choker", '<rect x="27" y="42.5" width="10" height="1.8" fill="#222"/><circle cx="32" cy="44.6" r=".9" fill="#c0392b"/>', None),
        "bowtie": ("Bow tie", '<path d="M32 47.5L27.5 45V50ZM32 47.5L36.5 45V50Z" fill="#c0392b"/><circle cx="32" cy="47.5" r="1.1" fill="#922b21"/>', None),
        "tie": ("Tie", '<path d="M31 46.5H33L34.2 58L32 61L29.8 58Z" fill="#2c3e50"/>', None),
        "collar": ("Collar", '<path d="M26 46L31.5 50L30 45ZM38 46L32.5 50L34 45Z" fill="#fff"/>', None),
        "scarf": ("Scarf", '<path d="M24 44Q32 50 40 44L41 48.5Q32 54 23 48.5Z" fill="#e67e22"/><rect x="34.5" y="49" width="4" height="10" rx="1" fill="#e67e22"/>'
                  '<path d="M35 52H38M35 55H38" stroke="#fff" stroke-width=".8"/>', None),
        "bandana": ("Bandana", '<path d="M25 45.5H39L32 55Z" fill="#c0392b"/><g fill="#fff"><circle cx="30" cy="48" r=".5"/><circle cx="34" cy="48" r=".5"/><circle cx="32" cy="51" r=".5"/></g>', None),
        "lei": ("Flower lei", "".join(flower(32 + 7 * math.sin(a / 10), 45 + 5 * math.cos(a / 10), .9, c, "#fff")
                                      for a, c in zip(range(-15, 16, 5), ["#ff6b81", "#feca57", "#ff9ff3", "#ff6b81", "#feca57", "#ff9ff3", "#ff6b81"])), None),
        "medal": ("Medal", '<path d="M28 44L30.5 52H33.5L36 44" fill="none" stroke="#2563eb" stroke-width="1.6"/><circle cx="32" cy="54" r="3" fill="#f1c40f" stroke="#c69c00" stroke-width=".6"/>'
                  + star(32, 54, 1.6, "#fff"), ("podium", "bronze")),
        "number_one": ("#1 chain", '<path d="M25.5 44Q32 53 38.5 44" fill="none" stroke="#f5c542" stroke-width="1.7" stroke-dasharray="1.4 .6"/>'
                       '<circle cx="32" cy="54" r="3.8" fill="#f5c542" stroke="#b8860b" stroke-width=".6"/>'
                       '<text x="32" y="56.2" font-size="6" font-weight="bold" text-anchor="middle" font-family="sans-serif" fill="#7a5200">1</text>'
                       '<circle cx="30.2" cy="52.4" r=".5" fill="#fff" fill-opacity=".8"/>', ("podium", "gold")),
        "diamonds": ("Diamond necklace", line("M24.5 45Q32 54 39.5 45", "#eef3f6", .7) + "".join(
            f'<path d="M{x} {y - s}l{s} {s}-{s} {s * 1.6}-{s}-{s * 1.6}z" fill="#bff6ff" stroke="#1e6fa8" stroke-width=".35"/>'
            f'<path d="M{x - s * .4} {y - s * .2}l{s * .4}-{s * .5}" stroke="#fff" stroke-width=".4"/>'
            for x, y, s in [(26.2, 48.4, 1.1), (28.8, 50.6, 1.3), (32, 52, 2), (35.2, 50.6, 1.3), (37.8, 48.4, 1.1)]) + star(34, 50, .9, "#fff"),
            ("collector", "silver")),
    },
    "earrings": {
        "none": ("None", "", None),
        "studs": ("Gold studs", both_ears('<circle cx="18.6" cy="31.6" r=".9" fill="#f1c40f"/>'), None),
        "silver_studs": ("Silver studs", both_ears('<circle cx="18.6" cy="31.6" r=".9" fill="#dfe6e9"/>'), None),
        "hoops": ("Gold hoops", both_ears('<circle cx="18.4" cy="33.8" r="2.2" fill="none" stroke="#f1c40f" stroke-width=".8"/>'), None),
        "silver_hoops": ("Silver hoops", both_ears('<circle cx="18.4" cy="33.8" r="2.2" fill="none" stroke="#cfd8dc" stroke-width=".8"/>'), None),
        "big_hoops": ("Big hoops", both_ears('<circle cx="18" cy="35.5" r="3.8" fill="none" stroke="#f1c40f" stroke-width=".9"/>'), None),
        "pearls": ("Pearls", both_ears('<circle cx="18.6" cy="32.4" r="1.2" fill="#fdfdf5" stroke="#d9d4c7" stroke-width=".3"/>'), None),
        "drops": ("Drops", both_ears('<path d="M18.6 31.5L17.2 35A1.5 1.5 0 0 0 20 35Z" fill="#3fa7ff"/>'), None),
        "stars": ("Stars", both_ears(star(18.6, 33, 1.5)), None),
        "hearts": ("Hearts", both_ears(heart(18.6, 33, .4, "#ff4d6d")), None),
        "cross": ("Cross", both_ears('<path d="M18.6 31.6V35.6M17.4 32.8H19.8" stroke="#dfe6e9" stroke-width=".7"/>'), None),
        "feathers": ("Feathers", both_ears('<path d="M18.6 31.6Q15.5 36 18 40Q20.5 36 18.6 31.6Z" fill="#16a085"/><path d="M18.6 32V39.5" stroke="#0e6655" stroke-width=".3"/>'), None),
        "diamonds": ("Diamonds", both_ears('<path d="M18.6 31.2L20.2 32.8L18.6 35.2L17 32.8Z" fill="#a5f3fc" stroke="#fff" stroke-width=".3"/>'), ("dailies", "silver")),
        "bolts": ("Lightning bolts", both_ears('<path d="M19 31.6L17.6 34.4H19L17.8 37.8L20.4 33.6H18.9L20 31.6Z" fill="#ffd32a" stroke="#c69c00" stroke-width=".25"/>'),
                  ("lightning", "silver")),
        "orbs": ("Glowing orbs", both_ears('<path d="M18.6 31.4V32.4" stroke="#cfd8dc" stroke-width=".4"/><circle cx="18.6" cy="34" r="2.8" fill="#00e5ff" opacity=".3"/>'
                                           '<circle cx="18.6" cy="34" r="1.6" fill="#7ef9ff"/><circle cx="18.1" cy="33.5" r=".5" fill="#fff"/>'), ("blind_instinct", "gold")),
    },
    "glasses": {
        "none": ("None", "", None),
        "round": ("Round", '<g fill="none" stroke="#333" stroke-width="1.5"><circle cx="27" cy="27.5" r="4.2"/><circle cx="37" cy="27.5" r="4.2"/><path d="M31.2 27.5H32.8"/></g>', None),
        "tiny": ("Tiny round", '<g fill="none" stroke="#8d6e63" stroke-width="1"><circle cx="27" cy="27.5" r="3"/><circle cx="37" cy="27.5" r="3"/><path d="M30 27.5H34"/></g>', None),
        "square": ("Square", '<g fill="none" stroke="#333" stroke-width="1.6"><rect x="22.5" y="24" width="9" height="7" rx="1.5"/><rect x="32.5" y="24" width="9" height="7" rx="1.5"/></g>', None),
        "thick": ("Thick", '<g fill="none" stroke="#111" stroke-width="2.4"><rect x="22.3" y="24.2" width="9.2" height="6.8" rx="2"/><rect x="32.5" y="24.2" width="9.2" height="6.8" rx="2"/><path d="M31.5 26.5H32.5"/></g>', None),
        "red": ("Red frames", '<g fill="none" stroke="#e74c3c" stroke-width="1.6"><rect x="22.5" y="24" width="9" height="7" rx="3"/><rect x="32.5" y="24" width="9" height="7" rx="3"/></g>', None),
        "half": ("Half rim", '<g fill="none" stroke="#333" stroke-width="1.7"><path d="M22.5 25.5Q27 23.5 31.5 25.5M32.5 25.5Q37 23.5 41.5 25.5M31.5 25.5H32.5"/></g>'
                 '<g fill="none" stroke="#333" stroke-opacity=".35" stroke-width=".6"><path d="M23 26Q23 31 27 31Q31 31 31 26M33 26Q33 31 37 31Q41 31 41 26"/></g>', None),
        "cat_eye": ("Cat eye", '<g fill="#fff" fill-opacity=".15" stroke="#6c3483" stroke-width="1.4"><path d="M21.5 24L31 25.5Q31 31 27 31Q23 31 22.5 26.5Z"/><path d="M42.5 24L33 25.5Q33 31 37 31Q41 31 41.5 26.5Z"/></g>', None),
        "aviator": ("Aviator", '<g stroke="#c69c00" stroke-width=".9"><path d="M22.5 25H31.5Q31.5 32 27 32Q22.5 32 22.5 25Z" fill="#5d6d7e" fill-opacity=".75"/>'
                    '<path d="M32.5 25H41.5Q41.5 32 37 32Q32.5 32 32.5 25Z" fill="#5d6d7e" fill-opacity=".75"/><path d="M31.5 25.6H32.5" fill="none"/></g>', None),
        "heart": ("Heart", heart(27, 28.3, 1.25, "#ff4d6d") + heart(37, 28.3, 1.25, "#ff4d6d") + '<path d="M30.5 26.5H33.5" stroke="#ff4d6d" stroke-width="1"/>', None),
        "star": ("Star", star(27, 27.5, 5, "#f1c40f") + star(37, 27.5, 5, "#f1c40f") + '<path d="M30.5 27H33.5" stroke="#f1c40f" stroke-width="1"/>', None),
        "3d": ("3D", '<rect x="22" y="24" width="20" height="7.5" rx="1" fill="#fff"/><rect x="23" y="25" width="8" height="5.5" fill="#e74c3c" fill-opacity=".85"/><rect x="33" y="25" width="8" height="5.5" fill="#00bcd4" fill-opacity=".85"/>', None),
        "goggles": ("Goggles", '<path d="M18 26.5H46" stroke="#2d3436" stroke-width="2.4"/><g fill="#7fd3f7" fill-opacity=".8" stroke="#2d3436" stroke-width="1.4"><circle cx="26.5" cy="27.5" r="4.4"/><circle cx="37.5" cy="27.5" r="4.4"/></g>', None),
        "eyepatch": ("Eyepatch", '<path d="M19 22L45 31" stroke="#111" stroke-width=".9"/><ellipse cx="37" cy="27.8" rx="4" ry="3.6" fill="#111"/>', None),
        "sunglasses": ("Shades", '<g fill="#222"><rect x="22" y="24.5" width="9.5" height="6.5" rx="2.5"/><rect x="32.5" y="24.5" width="9.5" height="6.5" rx="2.5"/><rect x="30" y="25.5" width="4" height="1.5"/></g>'
                       '<path d="M24 26H27" stroke="#fff" stroke-opacity=".5" stroke-linecap="round"/>', ("lightning", "bronze")),
        "monocle": ("Monocle", '<circle cx="37" cy="27.5" r="4.4" fill="#cfe8ff" fill-opacity=".35" stroke="#c69c00" stroke-width="1.5"/>'
                    '<path d="M41 30Q44 38 41 46" fill="none" stroke="#c69c00" stroke-width=".8"/>', ("hard_precision", "silver")),
        "vr": ("VR headset", '<path d="M17 27H47" stroke="#222" stroke-width="2"/><rect x="20.5" y="22.5" width="23" height="10" rx="3.5" fill="#ecf0f1" stroke="#bdc3c7"/>'
               '<rect x="22.5" y="24.5" width="19" height="6" rx="2.5" fill="#2d3436"/><path d="M24 26.5H30" stroke="#74b9ff" stroke-width=".8"/>', ("vision_2d", "silver")),
        "visor": ("Laser visor", '<rect x="20" y="24.5" width="24" height="5.5" rx="2.7" fill="#00e5ff" fill-opacity=".85"/><path d="M21.5 26H42.5" stroke="#fff" stroke-opacity=".7" stroke-width=".8"/>', ("lightning", "gold")),
        "pixel": ("Pixel shades", '<g fill="#111"><rect x="20" y="24.6" width="24" height="1.6"/><rect x="21.6" y="26.2" width="8" height="1.6"/>'
                  '<rect x="34.4" y="26.2" width="8" height="1.6"/><rect x="23.2" y="27.8" width="4.8" height="1.6"/><rect x="36" y="27.8" width="4.8" height="1.6"/></g>'
                  '<g fill="#fff"><rect x="23.2" y="26.2" width="1.6" height="1.6"/><rect x="36" y="26.2" width="1.6" height="1.6"/></g>', ("quick", "silver")),
        "gold_aviator": ("Gold aviators", '<g stroke="#b8860b" stroke-width=".9"><path d="M22.5 25H31.5Q31.5 32 27 32Q22.5 32 22.5 25Z" fill="#f5c542"/>'
                         '<path d="M32.5 25H41.5Q41.5 32 37 32Q32.5 32 32.5 25Z" fill="#f5c542"/><path d="M31.5 25.6H32.5" fill="none"/></g>'
                         '<path d="M24 26.5L27 29.5M34 26.5L37 29.5" stroke="#fff8d0" stroke-width="1.1" stroke-linecap="round"/>', ("hard_wins", "gold")),
    },
    "hat": {
        "none": ("None", "", None),
        "cap": ("Cap", '<path d="M17 22Q18 9 32 9Q46 9 47 22Z" fill="#e74c3c"/><path d="M44 21Q55 21 58 25L44 23Z" fill="#c0392b"/>', None),
        "backwards_cap": ("Backwards cap", '<path d="M17 22Q18 9 32 9Q46 9 47 22Z" fill="#3498db"/><path d="M20 21Q10 19 7 23L20 23Z" fill="#2178b5"/><rect x="29" y="17.5" width="6" height="2.5" rx="1" fill="#2178b5"/>', None),
        "beanie": ("Beanie", '<path d="M18 21Q18 6 32 6Q46 6 46 21Z" fill="#2c7be5"/><rect x="16.5" y="18" width="31" height="5.5" rx="2.7" fill="#1a5fc2"/><circle cx="32" cy="5" r="3.2" fill="#fff"/>', None),
        "bucket": ("Bucket hat", '<path d="M20 17Q21 7 32 7Q43 7 44 17Z" fill="#8e9a6b"/><path d="M14 21.5Q32 25 50 21.5L45 16.5H19Z" fill="#78845a"/>', None),
        "beret": ("Beret", '<ellipse cx="30" cy="13.5" rx="15" ry="5.5" fill="#c0392b" transform="rotate(-8 30 13.5)"/><circle cx="29" cy="8" r="1.3" fill="#c0392b"/>', None),
        "headband": ("Headband", '<path d="M19 21Q32 13 45 21" fill="none" stroke="#e74c3c" stroke-width="3.2"/>', None),
        "sweatband": ("Sweatband", '<path d="M19 20.5Q32 15 45 20.5L45.5 23.5Q32 18 18.5 23.5Z" fill="#fff"/><path d="M19.5 21.8Q32 16.6 44.5 21.8" stroke="#e74c3c" stroke-width=".8" fill="none"/>', None),
        "bandana": ("Bandana", '<path d="M18 21Q18 9 32 9Q46 9 46 21Z" fill="#c0392b"/><path d="M45 19L52 16L50 22Z" fill="#a93226"/>'
                    '<g fill="#fff">' + "".join(f'<circle cx="{x}" cy="{y}" r=".6"/>' for x, y in [(26, 13), (32, 12), (38, 13), (23, 17), (29, 16), (35, 16), (41, 17)]) + "</g>", None),
        "bow": ("Bow", '<g fill="#ff5fa2"><path d="M40 13L34 9V17ZM40 13L46 9V17Z"/><circle cx="40" cy="13" r="2"/></g>', None),
        "flower": ("Flower", flower(41, 14, 2.6, "#ff8fc8"), None),
        "flower_crown": ("Flower crown", "".join(flower(x, y, 1.6, c) for x, y, c in
                                                 [(20, 19, "#ff8fc8"), (25, 15.5, "#feca57"), (32, 14, "#ff6b81"), (39, 15.5, "#a29bfe"), (44, 19, "#ff8fc8")]), None),
        "tiara": ("Tiara", '<path d="M23 17L25 12L28 15L32 9L36 15L39 12L41 17Q32 14 23 17Z" fill="#dfe6e9" stroke="#b2bec3" stroke-width=".4"/><circle cx="32" cy="12.5" r="1.2" fill="#e84393"/>', None),
        "top_hat": ("Top hat", '<rect x="23" y="-2" width="18" height="16" fill="#222"/><rect x="23" y="10" width="18" height="3" fill="#c0392b"/><ellipse cx="32" cy="15" rx="15" ry="3" fill="#222"/>', None),
        "cowboy": ("Cowboy hat", '<path d="M20 17Q21 4 28 6Q32 9 36 6Q43 4 44 17Z" fill="#a0522d"/><rect x="20.5" y="13.5" width="23" height="2.5" fill="#6e3b1e"/>'
                   '<path d="M6 15Q32 25 58 15Q52 21 32 21Q12 21 6 15Z" fill="#8b4513"/>', None),
        "party": ("Party hat", '<path d="M24 15L33 -3L40 15Z" fill="#9b59b6"/><path d="M27.5 8L36.5 8.5M25.8 12L38.5 12.5" stroke="#f1c40f" stroke-width="1.4"/><circle cx="33" cy="-2.5" r="2.4" fill="#f1c40f"/>', None),
        "chef": ("Chef hat", '<circle cx="25" cy="8" r="6" fill="#fff"/><circle cx="32" cy="5" r="7" fill="#fff"/><circle cx="39" cy="8" r="6" fill="#fff"/>'
                 '<rect x="20" y="9" width="24" height="9" fill="#fff"/><path d="M20 18H44" stroke="#dfe6e9"/>', None),
        "hard_hat": ("Hard hat", '<path d="M19 19Q19 6 32 6Q45 6 45 19Z" fill="#f1c40f"/><rect x="15" y="18" width="34" height="3" rx="1.5" fill="#d4ac0d"/><rect x="30.5" y="6" width="3" height="12" fill="#d4ac0d"/>', None),
        "bunny_ears": ("Bunny ears", '<path d="M19 21Q32 13 45 21" fill="none" stroke="#fff" stroke-width="2.2"/>'
                       '<g fill="#fff" stroke="#ddd" stroke-width=".4"><ellipse cx="26" cy="6" rx="3" ry="9" transform="rotate(-12 26 6)"/><ellipse cx="38" cy="6" rx="3" ry="9" transform="rotate(12 38 6)"/></g>'
                       '<g fill="#ffb3c6"><ellipse cx="26" cy="6" rx="1.4" ry="6.5" transform="rotate(-12 26 6)"/><ellipse cx="38" cy="6" rx="1.4" ry="6.5" transform="rotate(12 38 6)"/></g>', None),
        "cat_ears": ("Cat ears", '<path d="M19 21Q32 13 45 21" fill="none" stroke="#222" stroke-width="2.2"/><path d="M20 17L22 6L29 13ZM44 17L42 6L35 13Z" fill="#222"/>'
                     '<path d="M22 14L23 9L26.5 12.5ZM42 14L41 9L37.5 12.5Z" fill="#ff8fc8"/>', None),
        "horns": ("Devil horns", '<path d="M22 15Q18 9 21 4Q22 10 26 13ZM42 15Q46 9 43 4Q42 10 38 13Z" fill="#e74c3c"/>', None),
        "antennae": ("Antennae", '<path d="M27 14Q24 7 21 4M37 14Q40 7 43 4" stroke="#2d3436" stroke-width="1" fill="none"/><circle cx="21" cy="4" r="2" fill="#2ecc71"/><circle cx="43" cy="4" r="2" fill="#2ecc71"/>', None),
        "headphones": ("Headphones", '<path d="M17 28Q17 8 32 8Q47 8 47 28" fill="none" stroke="#333" stroke-width="3"/><rect x="14" y="23" width="6" height="11" rx="2" fill="#e74c3c"/><rect x="44" y="23" width="6" height="11" rx="2" fill="#e74c3c"/>', ("quick", "silver")),
        "viking": ("Viking helmet", '<path d="M19 21Q19 7 32 7Q45 7 45 21Z" fill="#95a5a6"/><rect x="18" y="18.5" width="28" height="3.5" fill="#7f8c8d"/>'
                   '<path d="M19 15Q11 13 10 4Q15 10 20 11ZM45 15Q53 13 54 4Q49 10 44 11Z" fill="#f5e6c8"/>', ("hard_wins", "silver")),
        "wizard": ("Wizard hat", '<path d="M18 17L34 0L46 17Z" fill="#5b2c83"/><ellipse cx="32" cy="17" rx="16" ry="3" fill="#4a2370"/>' + star(33, 9, 2.5), ("blind_instinct", "silver")),
        "halo": ("Halo", '<ellipse cx="32" cy="6" rx="11" ry="3" fill="none" stroke="#f1c40f" stroke-width="2.5"/>', ("flawless", "silver")),
        "laurel": ("Laurel", '<path d="M19 31Q14 16 26 10M45 31Q50 16 38 10" fill="none" stroke="#27ae60" stroke-width="3" stroke-dasharray="3 1.5"/>', ("on_fire", "gold")),
        "crown": ("Crown", '<path d="M20 14L22 3L27 9L32 1L37 9L42 3L44 14Z" fill="#f1c40f" stroke="#c69c00"/><circle cx="32" cy="10" r="1.6" fill="#e74c3c"/>', ("podium", "gold")),
        "champion_crown": ("Champion's crown", '<path d="M19 15Q19 4 32 3Q45 4 45 15Z" fill="#b3123a"/>'
                           '<path d="M18 18L17 6L23 11L27 3L32 9L37 3L41 11L47 6L46 18Z" fill="#f5c542" stroke="#b8860b" stroke-width=".6"/>'
                           '<g fill="#fdfdf5"><circle cx="17" cy="6" r="1.2"/><circle cx="27" cy="3" r="1.2"/><circle cx="37" cy="3" r="1.2"/><circle cx="47" cy="6" r="1.2"/></g>'
                           '<path d="M32 0V5M30 2H34" stroke="#f5c542" stroke-width="1.2"/>'
                           '<circle cx="32" cy="13" r="1.8" fill="#e11d48"/><circle cx="24.5" cy="14" r="1.3" fill="#2563eb"/><circle cx="39.5" cy="14" r="1.3" fill="#16a34a"/>'
                           '<rect x="17" y="17" width="30" height="3.8" rx="1.5" fill="#fff"/>'
                           '<g fill="#222">' + "".join(f'<path d="M{x} 18l.5 1.3-.5-.4-.5.4z"/>' for x in range(20, 46, 5)) + "</g>",
                           ("reign", "gold")),
        "samurai": ("Samurai helmet", '<path d="M17 19Q17 6 32 6Q47 6 47 19Z" fill="#2d2d3a"/><path d="M20 12H44M18.5 16H45.5" stroke="#4a4a60" stroke-width=".8"/>'
                    '<path d="M15 19H49L46.5 22H17.5Z" fill="#3d3d4f"/><path d="M16 20L12 28L19 23ZM48 20L52 28L45 23Z" fill="#2d2d3a"/>'
                    '<path d="M32 13Q22 11 17 0Q26 7 32 8Q38 7 47 0Q42 11 32 13Z" fill="#f5c542" stroke="#b8860b" stroke-width=".4"/>'
                    '<circle cx="32" cy="13" r="2" fill="#c0392b" stroke="#f5c542" stroke-width=".5"/>', ("unbeaten", "legendary")),
        "star_orbit": ("Star orbit", '<ellipse cx="32" cy="9" rx="18" ry="4.5" fill="none" stroke="#ffd32a" stroke-opacity=".35" stroke-width="2.4"/>'
                       '<ellipse cx="32" cy="9" rx="18" ry="4.5" fill="none" stroke="#fff3b0" stroke-width=".7" stroke-dasharray="2.5 1.5"/>'
                       + star(14, 9, 3.2, "#ffc312") + star(32, 4.5, 4, "#ffd32a") + star(50, 9, 3.2, "#ffc312")
                       + star(22, 13, 2.4, "#fff3b0") + star(42, 13, 2.4, "#fff3b0"), ("collector", "gold")),
    },
    "pet": {
        "none": ("None", "", None),
        "cat": ("Cat", pet('<path d="M-6.5-2L-5.5-9.5L-1.5-5ZM6.5-2L5.5-9.5L1.5-5Z" fill="#e67e22"/><circle r="7" fill="#f39c12"/>'
                           f'<circle cx="-2.5" cy="-1" r="1.1" fill="{INK}"/><circle cx="2.5" cy="-1" r="1.1" fill="{INK}"/><path d="M-1 1.5H1L0 2.6Z" fill="#ff6b81"/>'
                           '<path d="M-3 2.5H-8M-3 3.5L-7.5 5M3 2.5H8M3 3.5L7.5 5" stroke="#7a3e1d" stroke-width=".5"/>'), None),
        "black_cat": ("Black cat", pet('<path d="M-6.5-2L-5.5-9.5L-1.5-5ZM6.5-2L5.5-9.5L1.5-5Z" fill="#222"/><circle r="7" fill="#2d3436"/>'
                                       '<ellipse cx="-2.5" cy="-1" rx="1.3" ry="1.5" fill="#f1c40f"/><ellipse cx="2.5" cy="-1" rx="1.3" ry="1.5" fill="#f1c40f"/>'
                                       f'<path d="M-2.5-2.2V.2M2.5-2.2V.2" stroke="{INK}" stroke-width=".6"/><path d="M-1 1.5H1L0 2.6Z" fill="#ff6b81"/>'), None),
        "dog": ("Dog", pet('<circle r="7" fill="#c8874a"/><ellipse cx="-6.5" cy="-1" rx="2.6" ry="5" fill="#7a4a24" transform="rotate(15 -6.5 -1)"/>'
                           '<ellipse cx="6.5" cy="-1" rx="2.6" ry="5" fill="#7a4a24" transform="rotate(-15 6.5 -1)"/><ellipse cy="3" rx="4" ry="3" fill="#f5deb3"/>'
                           f'<circle cx="-2.5" cy="-2" r="1.1" fill="{INK}"/><circle cx="2.5" cy="-2" r="1.1" fill="{INK}"/><ellipse cy="1.6" rx="1.5" ry="1.1" fill="{INK}"/>'), None),
        "puppy": ("Spotty pup", pet('<circle r="7" fill="#fff" stroke="#ddd" stroke-width=".4"/><ellipse cx="-6.3" cy="-1" rx="2.4" ry="4.6" fill="#2d3436" transform="rotate(15 -6.3 -1)"/>'
                                    '<ellipse cx="6.3" cy="-1" rx="2.4" ry="4.6" fill="#2d3436" transform="rotate(-15 6.3 -1)"/><circle cx="2.8" cy="-2.2" r="2.4" fill="#2d3436"/>'
                                    f'<circle cx="-2.5" cy="-2" r="1.1" fill="{INK}"/><circle cx="2.5" cy="-2" r="1" fill="#fff"/><ellipse cy="2" rx="1.5" ry="1.1" fill="{INK}"/>'
                                    '<path d="M-1 4Q0 5.5 1 4" fill="#ff6b81"/>'), None),
        "bunny": ("Bunny", pet('<ellipse cx="-2.5" cy="-9" rx="2" ry="5.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/><ellipse cx="2.5" cy="-9" rx="2" ry="5.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/>'
                               '<ellipse cx="-2.5" cy="-9" rx=".9" ry="3.8" fill="#ffb3c6"/><ellipse cx="2.5" cy="-9" rx=".9" ry="3.8" fill="#ffb3c6"/>'
                               f'<circle r="6.5" fill="#f4f4f4" stroke="#ccc" stroke-width=".5"/><circle cx="-2.3" cy="-1" r="1" fill="{INK}"/><circle cx="2.3" cy="-1" r="1" fill="{INK}"/><path d="M-1 1.5H1L0 2.5Z" fill="#ff6b81"/>'), None),
        "hamster": ("Hamster", pet('<circle cx="-5" cy="-5" r="2.3" fill="#d9955a"/><circle cx="5" cy="-5" r="2.3" fill="#d9955a"/><circle cx="-5" cy="-5" r="1.1" fill="#ffb3c6"/><circle cx="5" cy="-5" r="1.1" fill="#ffb3c6"/>'
                                   '<ellipse rx="7" ry="6.2" fill="#e8b07a"/><ellipse cx="-3.6" cy="2" rx="2.5" ry="1.9" fill="#fff1e0"/><ellipse cx="3.6" cy="2" rx="2.5" ry="1.9" fill="#fff1e0"/>'
                                   f'<circle cx="-2.4" cy="-1.5" r="1" fill="{INK}"/><circle cx="2.4" cy="-1.5" r="1" fill="{INK}"/><circle cy=".8" r=".7" fill="#ff6b81"/>'), None),
        "mouse": ("Mouse", pet('<circle cx="-5.5" cy="-5" r="3.6" fill="#b2bec3"/><circle cx="5.5" cy="-5" r="3.6" fill="#b2bec3"/><circle cx="-5.5" cy="-5" r="2.2" fill="#ffb3c6"/><circle cx="5.5" cy="-5" r="2.2" fill="#ffb3c6"/>'
                               f'<circle r="6" fill="#b2bec3"/><circle cx="-2.2" cy="-1" r=".95" fill="{INK}"/><circle cx="2.2" cy="-1" r=".95" fill="{INK}"/><circle cy="2" r=".9" fill="#ff6b81"/>'
                               '<path d="M-2 2.5H-7M-2 3.2L-6.5 4.5M2 2.5H7M2 3.2L6.5 4.5" stroke="#636e72" stroke-width=".4"/>'), None),
        "bear": ("Bear", pet('<circle cx="-5.5" cy="-5.5" r="2.6" fill="#8d5524"/><circle cx="5.5" cy="-5.5" r="2.6" fill="#8d5524"/><circle r="7" fill="#8d5524"/>'
                             f'<ellipse cy="2.4" rx="3.4" ry="2.6" fill="#d7b48f"/><circle cx="-2.5" cy="-1.6" r="1" fill="{INK}"/><circle cx="2.5" cy="-1.6" r="1" fill="{INK}"/><ellipse cy="1.4" rx="1.2" ry=".9" fill="{INK}"/>'), None),
        "panda": ("Panda", pet('<circle cx="-5.5" cy="-5.5" r="2.5" fill="#222"/><circle cx="5.5" cy="-5.5" r="2.5" fill="#222"/><circle r="7" fill="#fff" stroke="#ccc" stroke-width=".4"/>'
                               '<ellipse cx="-2.6" cy="-1" rx="1.8" ry="2.3" fill="#222" transform="rotate(20 -2.6 -1)"/><ellipse cx="2.6" cy="-1" rx="1.8" ry="2.3" fill="#222" transform="rotate(-20 2.6 -1)"/>'
                               f'<circle cx="-2.4" cy="-1.2" r=".6" fill="#fff"/><circle cx="2.4" cy="-1.2" r=".6" fill="#fff"/><ellipse cy="2.2" rx="1.2" ry=".8" fill="{INK}"/>'), None),
        "koala": ("Koala", pet('<circle cx="-6.2" cy="-3" r="3.6" fill="#a4b0be"/><circle cx="6.2" cy="-3" r="3.6" fill="#a4b0be"/><circle cx="-6.2" cy="-3" r="2" fill="#dfe4ea"/><circle cx="6.2" cy="-3" r="2" fill="#dfe4ea"/>'
                               f'<circle r="6.3" fill="#a4b0be"/><circle cx="-2.4" cy="-1.5" r=".9" fill="{INK}"/><circle cx="2.4" cy="-1.5" r=".9" fill="{INK}"/><ellipse cy="1.8" rx="1.6" ry="2.2" fill="#2d3436"/>'), None),
        "pig": ("Pig", pet('<path d="M-6-3L-5-8.5L-1.5-5.5ZM6-3L5-8.5L1.5-5.5Z" fill="#ff9fb3"/><circle r="6.8" fill="#ffb8c6"/><ellipse cy="2" rx="3" ry="2.2" fill="#ff9fb3"/>'
                           f'<circle cx="-1" cy="2" r=".55" fill="#c0556b"/><circle cx="1" cy="2" r=".55" fill="#c0556b"/><circle cx="-2.6" cy="-2" r=".95" fill="{INK}"/><circle cx="2.6" cy="-2" r=".95" fill="{INK}"/>'), None),
        "frog": ("Frog", pet('<circle cx="-3.8" cy="-4" r="2.8" fill="#6ab04c"/><circle cx="3.8" cy="-4" r="2.8" fill="#6ab04c"/><ellipse cy="1" rx="7" ry="5.5" fill="#6ab04c"/>'
                             f'<circle cx="-3.8" cy="-4" r="1.8" fill="#fff"/><circle cx="3.8" cy="-4" r="1.8" fill="#fff"/><circle cx="-3.6" cy="-3.8" r=".9" fill="{INK}"/><circle cx="3.6" cy="-3.8" r=".9" fill="{INK}"/>'
                             '<path d="M-3 2.4Q0 4.6 3 2.4" fill="none" stroke="#2d5a1b" stroke-width=".7"/><circle cx="-4.6" cy="2" r="1" fill="#ff8fa3" opacity=".6"/><circle cx="4.6" cy="2" r="1" fill="#ff8fa3" opacity=".6"/>'), None),
        "chick": ("Chick", pet('<path d="M-1-6Q0-9 1-6Q2-8.5 2.6-5.6" fill="#f6c90e"/><circle r="6" fill="#ffd32a"/><ellipse cx="4" cy="1.5" rx="2.4" ry="3.2" fill="#f6c90e"/>'
                               f'<circle cx="-2.2" cy="-1.5" r=".9" fill="{INK}"/><circle cx="1.6" cy="-1.5" r=".9" fill="{INK}"/><path d="M-1.4.2H1L-.2 2Z" fill="#f39c12"/>'), None),
        "penguin": ("Penguin", pet('<ellipse rx="6" ry="7.5" fill="#2d3436"/><ellipse cy="2" rx="4" ry="5" fill="#fff"/><ellipse cx="-2" cy="-3" rx="1.6" ry="1.8" fill="#fff"/><ellipse cx="2" cy="-3" rx="1.6" ry="1.8" fill="#fff"/>'
                                   f'<circle cx="-1.8" cy="-2.8" r=".75" fill="{INK}"/><circle cx="1.8" cy="-2.8" r=".75" fill="{INK}"/><path d="M-1.5-1H1.5L0 1Z" fill="#f39c12"/>'
                                   '<ellipse cx="-2.4" cy="7.2" rx="1.8" ry=".9" fill="#f39c12"/><ellipse cx="2.4" cy="7.2" rx="1.8" ry=".9" fill="#f39c12"/>'), None),
        "turtle": ("Turtle", pet('<circle cx="7.2" cy="-.5" r="2.8" fill="#8bc34a"/><circle cx="8" cy="-1.2" r=".6" fill="#1b0f0a"/><ellipse cx="-4.5" cy="4.5" rx="1.8" ry="1.3" fill="#8bc34a"/><ellipse cx="3.5" cy="4.5" rx="1.8" ry="1.3" fill="#8bc34a"/>'
                                 '<path d="M-7.5 3.5Q-7.5-5.5 0-5.5Q7.5-5.5 7.5 3.5Z" fill="#27ae60"/><path d="M-3.5-3.5L0-1L3.5-3.5M0-1V3.5M-6 1.5L-3.5-1M6 1.5L3.5-1" stroke="#1e8449" stroke-width=".7" fill="none"/>'), None),
        "bird": ("Bird", pet('<ellipse cy="1" rx="5.5" ry="7" fill="#2ecc71"/><ellipse cx="2" cy="2.5" rx="3" ry="4.5" fill="#1e9e57"/>'
                             f'<circle cx="-1.5" cy="-2.5" r="1.1" fill="{INK}"/><path d="M-5-1.5L-9 0L-5 1Z" fill="#f39c12"/><path d="M-1-6Q1-10 3-6" fill="#e74c3c"/>'), None),
        "goldfish": ("Goldfish bowl", pet('<circle r="7.2" fill="#a8e6ff" fill-opacity=".55" stroke="#74b9ff" stroke-width=".7"/><path d="M-7 -2.5H7" stroke="#74b9ff" stroke-width=".5"/>'
                                          '<ellipse cx="-.5" cy="1.5" rx="3" ry="2" fill="#ff7f1a"/><path d="M2.3 1.5L5 -.3V3.3Z" fill="#ff7f1a"/><circle cx="-2" cy="1" r=".5" fill="#1b0f0a"/>'), None),
        "ghost": ("Ghost", pet('<path d="M-6 7V-1Q-6-7.5 0-7.5Q6-7.5 6-1V7L4 5.5 2 7 0 5.5-2 7-4 5.5Z" fill="#f8f9fa" stroke="#ced6e0" stroke-width=".5"/>'
                               f'<ellipse cx="-2.2" cy="-1.5" rx="1" ry="1.4" fill="{INK}"/><ellipse cx="2.2" cy="-1.5" rx="1" ry="1.4" fill="{INK}"/><ellipse cy="2" rx="1" ry="1.2" fill="{INK}"/>'), None),
        "fox": ("Fox", pet('<path d="M-7-1L-6-10L-2-5H2L6-10L7-1Q7 7 0 8Q-7 7-7-1Z" fill="#e8742c"/><path d="M-6.5 1Q0 10 6.5 1Q3 4 0 4Q-3 4-6.5 1Z" fill="#fff"/>'
                           f'<circle cx="-2.5" cy="-1" r="1.1" fill="{INK}"/><circle cx="2.5" cy="-1" r="1.1" fill="{INK}"/><circle cy="3.5" r="1.2" fill="{INK}"/>'), ("daily_run", "silver")),
        "owl": ("Owl", pet('<path d="M-6-6L-4-10L-2-7ZM6-6L4-10L2-7Z" fill="#6b4226"/><ellipse cy="0" rx="7" ry="8" fill="#8b5a2b"/>'
                           '<circle cx="-2.8" cy="-2" r="2.8" fill="#fff"/><circle cx="2.8" cy="-2" r="2.8" fill="#fff"/><circle cx="-2.8" cy="-2" r="1.4" fill="#f1c40f"/><circle cx="2.8" cy="-2" r="1.4" fill="#f1c40f"/>'
                           f'<circle cx="-2.8" cy="-2" r=".7" fill="{INK}"/><circle cx="2.8" cy="-2" r=".7" fill="{INK}"/><path d="M-1 1H1L0 3Z" fill="#f39c12"/><ellipse cy="5" rx="3.5" ry="2.2" fill="#d9b48f"/>'), ("blind_wins", "silver")),
        "unicorn": ("Unicorn", pet('<path d="M-1-6L0-13L1-6Z" fill="#f1c40f"/><path d="M-6-3Q-8-8-3-7Q-5-10 0-8.5Q-2-6-6-3Z" fill="#a29bfe"/><circle r="6.5" fill="#fff" stroke="#dfe4ea" stroke-width=".5"/>'
                                   '<path d="M-5.5-4Q-8 2-5 6Q-6 0-3.5-4Z" fill="#fd79a8"/><path d="M-3.4-1Q-2.4-.2-1.4-1M1.4-1Q2.4-.2 3.4-1" stroke="#1b0f0a" stroke-width=".7" fill="none"/>'
                                   '<circle cx="-3.6" cy="1.6" r="1" fill="#ffb3c6"/><circle cx="3.6" cy="1.6" r="1" fill="#ffb3c6"/>'), ("popular", "bronze")),
        "dragon": ("Dragon", pet('<path d="M-5-5L-7-11L-2-6ZM5-5L7-11L2-6Z" fill="#f1c40f"/><circle r="7" fill="#c0392b"/><ellipse cy="3.5" rx="4" ry="2.8" fill="#e74c3c"/>'
                                 '<ellipse cx="-2.6" cy="-1.5" rx="1.4" ry="1.7" fill="#f1c40f"/><ellipse cx="2.6" cy="-1.5" rx="1.4" ry="1.7" fill="#f1c40f"/>'
                                 f'<path d="M-2.6-2.8V-.2M2.6-2.8V-.2" stroke="{INK}" stroke-width=".7"/>'
                                 '<circle cx="-1.3" cy="3" r=".6" fill="#7a1f1f"/><circle cx="1.3" cy="3" r=".6" fill="#7a1f1f"/><path d="M7 1Q12-2 14 2Q11 1 12 5Q10 3 7 3Z" fill="#ff9f1a"/>'), ("wins", "gold")),
        "phoenix": ("Phoenix", pet('<path d="M3 2Q12 0 14-8Q12-2 16-1Q12 4 6 6Z" fill="#ffb01f"/><path d="M3 3Q10 3 12-3Q11 2 14 2Q10 6 5 6Z" fill="#ff5e1f"/>'
                                   '<ellipse cy="1" rx="5.5" ry="6.5" fill="#e63b2e"/><ellipse cx="-.5" cy="3" rx="3" ry="3.6" fill="#ffb01f"/>'
                                   '<path d="M-2-5Q-4-11 0-9Q0-13 3-9Q5-11 3-5Z" fill="#ffd32a"/>'
                                   f'<circle cx="-2" cy="-1.5" r="1.1" fill="{INK}"/><circle cx="-2.3" cy="-1.9" r=".35" fill="#fff"/><path d="M-5-1L-9 .5L-5 1.5Z" fill="#ffd32a"/>'),
                    ("on_fire", "gold")),
        "octopus": ("Octopus", pet('<g fill="#9b59b6"><path d="M-6 2Q-8 8-5 8Q-4 5-3 4ZM-3 3Q-4 9-1 9Q0 6 0 4ZM0 4Q1 9 3 9Q4 6 3 3ZM3 4Q5 8 6 7Q7 4 6 2Z"/>'
                                   '<ellipse cy="-1" rx="6.5" ry="6.5"/></g><circle cx="-2.3" cy="-1" r="1.4" fill="#fff"/><circle cx="2.3" cy="-1" r="1.4" fill="#fff"/>'
                                   f'<circle cx="-2.1" cy="-.8" r=".8" fill="{INK}"/><circle cx="2.5" cy="-.8" r=".8" fill="{INK}"/>'
                                   '<circle cx="-4" cy="-4" r=".8" fill="#c39bd3"/><circle cx="3.6" cy="-4.6" r="1" fill="#c39bd3"/>'
                                   f'<path d="M-1 2.4Q0 3.4 1 2.4" stroke="{INK}" stroke-width=".5" fill="none"/>'), ("blind_wins", "gold")),
    },
}

def ev(key):
    return ("ev_" + key, "any")  # unlocked by that event's badge, from any year


# Event items: only earned by finishing a seasonal or holiday challenge while it runs (see events.py)
PARTS["hat"].update({
    "ev_beanie": ("Knitted beanie", '<path d="M18 21Q18 6 32 6Q46 6 46 21Z" fill="#d94b4b"/><path d="M19.5 12H44.5M18.5 16.5H45.5" stroke="#fff" stroke-width="1.6" stroke-dasharray="2 1.6"/>'
                  '<rect x="16.5" y="18" width="31" height="5.5" rx="2.7" fill="#f4f4f4"/><path d="M19 19V22.5M22 19V22.5M25 19V22.5M28 19V22.5M31 19V22.5M34 19V22.5M37 19V22.5M40 19V22.5M43 19V22.5" stroke="#d0d7de" stroke-width=".8"/>'
                  '<circle cx="32" cy="4.5" r="3.6" fill="#f4f4f4"/><circle cx="31" cy="3.6" r="1.2" fill="#fff"/>', ev("winter")),
    "ev_blossom": ("Blossom crown", '<path d="M19 20Q32 12 45 20" fill="none" stroke="#5a8f3a" stroke-width="1.4"/>' + "".join(
        flower(x, y, r, c, "#fff3b0") for x, y, r, c in [(19.5, 19.5, 1.7, "#ffc4dd"), (24.5, 16, 2, "#ff9cc6"), (32, 14.5, 2.4, "#ffc4dd"),
                                                          (39.5, 16, 2, "#ff9cc6"), (44.5, 19.5, 1.7, "#ffc4dd")]), ev("spring")),
    "ev_sunhat": ("Straw sun hat", '<path d="M8 19Q32 28 56 19Q50 15 44 15H20Q14 15 8 19Z" fill="#e9c46a"/><path d="M20 16Q20 5 32 5Q44 5 44 16Z" fill="#f2d48a"/>'
                  '<path d="M20 13.5Q32 16.5 44 13.5L44 16Q32 19 20 16Z" fill="#e76f51"/><path d="M12 19.5Q32 26 52 19.5" fill="none" stroke="#c9a14a" stroke-width=".6" stroke-dasharray="1.5 1"/>', ev("summer")),
    "ev_jester": ("Jester hat", '<path d="M18 20Q17 8 26 9Q20 3 11 7Q14 12 18 20Z" fill="#6c3fc4"/><path d="M46 20Q47 8 38 9Q44 3 53 7Q50 12 46 20Z" fill="#2f80c4"/>'
                  '<path d="M18 20Q20 6 32 2Q44 6 46 20Z" fill="#e8a020"/><path d="M32 2V20" stroke="#000" stroke-opacity=".15"/>'
                  '<rect x="17" y="18" width="30" height="4" rx="2" fill="#2d2d3a"/><g fill="#f5c542"><circle cx="11" cy="7" r="2"/><circle cx="53" cy="7" r="2"/><circle cx="32" cy="2" r="2"/></g>', ev("fools")),
    "ev_witch": ("Witch hat", '<path d="M21 17L30 1Q33 -1 36 3L41 9L37 8L43 17Z" fill="#3b2357"/><path d="M22.5 14.5H42" stroke="#ff7518" stroke-width="2.2"/>'
                 '<rect x="29.5" y="12.5" width="4" height="4" fill="none" stroke="#f5c542" stroke-width=".9"/><ellipse cx="32" cy="18" rx="17" ry="3" fill="#2a1840"/>', ev("halloween")),
    "ev_santa": ("Santa hat", '<path d="M18 20Q20 4 34 4Q46 5 50 16L46 17Q42 10 40 10Q44 15 46 20Z" fill="#d62839"/>'
                 '<rect x="16.5" y="17.5" width="31" height="5.5" rx="2.7" fill="#fff"/><circle cx="49" cy="17" r="3.2" fill="#fff"/>'
                 '<path d="M22 9Q28 5 34 6" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="1.4" stroke-linecap="round"/>', ev("christmas")),
    "ev_cake": ("Birthday-cake hat", '<rect x="22" y="9" width="20" height="10" rx="2" fill="#f7d9a8"/><path d="M22 12Q24.5 15 27 12T32 12T37 12T42 12V9H22Z" fill="#ff8fc8"/>'
                '<rect x="21" y="18" width="22" height="3" rx="1.2" fill="#fff"/><rect x="31" y="2.5" width="2" height="6.5" fill="#55acee"/>'
                '<path d="M32 -1.5Q34.2 1.2 32 2.8Q29.8 1.2 32 -1.5Z" fill="#ffb01f"/><g fill="#e74c3c"><circle cx="25.5" cy="15.5" r=".8"/><circle cx="38.5" cy="15.5" r=".8"/></g>', ev("birthday")),
})
PARTS["neck"].update({
    "ev_scarf": ("Plaid scarf", '<path d="M24 44Q32 50 40 44L41 48.5Q32 54 23 48.5Z" fill="#b5461f"/><rect x="34.5" y="49" width="4.5" height="11" rx="1" fill="#b5461f"/>'
                 '<path d="M24.5 46.2Q32 51.5 40.5 46.2M35.5 49V60M37.8 49V60M34.5 53H39M34.5 56.5H39" stroke="#f2b544" stroke-width=".6" fill="none"/>'
                 '<path d="M35 60V62M36.5 60V62M38 60V62" stroke="#b5461f" stroke-width=".7"/>', ev("autumn")),
    "ev_knot": ("Lucky red knot", line("M27 44.5Q32 49 37 44.5", "#c0392b", .9) + '<g transform="translate(32 52) rotate(45)" fill="none" stroke="#d62839" stroke-width="1.3">'
                '<rect x="-3" y="-3" width="6" height="6" rx="1"/><path d="M-3 0H3M0-3V3"/></g><path d="M31 56L29.5 61M33 56L34.5 61" stroke="#d62839" stroke-width="1"/>'
                '<circle cx="32" cy="52" r="1" fill="#f5c542"/>', ev("lunar")),
    "ev_star": ("Gold star pin", line("M27 44.5Q32 49.5 37 44.5", "#f1c40f", .8) + star(32, 51.5, 4, "#f5c542") + star(32, 51.5, 1.8, "#fff3b0"), ev("eidfitr")),
    "ev_pi": ("Pi pin", line("M27 44.5Q32 49.5 37 44.5", "#cfd8dc", .8) + '<circle cx="32" cy="52" r="3.8" fill="#6b4fd8" stroke="#fff" stroke-width=".6"/>'
              '<text x="32" y="54.3" font-size="6.2" font-weight="bold" text-anchor="middle" font-family="serif" fill="#fff">π</text>', ev("pi")),
})
PARTS["pet"].update({
    "ev_toast": ("Champagne toast", pet("".join(
        f'<g transform="translate({x} 1) rotate({a})"><path d="M0-1V5.4M-2 5.6H2" stroke="#8a6a12" stroke-width=".8" stroke-linecap="round"/>'
        '<path d="M-2.4-9L-1.8-2.6Q0 .4 1.8-2.6L2.4-9Z" fill="#fff" fill-opacity=".75" stroke="#8a6a12" stroke-width=".5"/><path d="M-2.2-6.6L-1.7-2.7Q0-.2 1.7-2.7L2.2-6.6Z" fill="#f2b81f"/>'
        '<g fill="#fff"><circle cx="-.6" cy="-3" r=".4"/><circle cx=".7" cy="-4.4" r=".35"/><circle cx="-.3" cy="-5.6" r=".3"/></g></g>' for x, a in [(-4.6, 16), (4.6, -16)])
        + star(0, -11.5, 2, "#f2b81f") + star(-5, -11, 1.1, "#e0861a") + star(5, -11, 1.1, "#e0861a")), ev("newyear")),
    "ev_candle": ("Lit candle", pet('<circle cy="-8" r="6" fill="#ffd257" fill-opacity=".35"/><path d="M0-12.5Q3.2-8.4 0-6Q-3.2-8.4 0-12.5Z" fill="#ff9a1f"/><path d="M0-10Q1.5-7.8 0-6.5Q-1.5-7.8 0-10Z" fill="#fff3b0"/>'
                                    f'<path d="M0-6.4V-4.8" stroke="{INK}" stroke-width=".6"/><rect x="-2.6" y="-5" width="5.2" height="11" rx=".8" fill="#eaf1fd" stroke="#1f5fbf" stroke-width=".5"/>'
                                    '<path d="M-2.6-1.5L2.6-4M-2.6 2L2.6-.5M-2.6 5.5L2.6 3" stroke="#1f5fbf" stroke-width="1.1"/><path d="M-5.5 6H5.5L4 8.6H-4Z" fill="#c9a227" stroke="#7a5f10" stroke-width=".4"/>'), ev("hanukkah")),
    "ev_balloon": ("Heart balloon", pet(
        '<path d="M2 6Q0 12 3 17" fill="none" stroke="#888" stroke-width=".5"/>' + heart(2, -2, 2.2, "#e63970")
        + '<path d="M-2.5-5.5Q-1.5-7 0-6.5" stroke="#fff" stroke-opacity=".7" stroke-width=".7" fill="none" stroke-linecap="round"/><path d="M1.2 4.4L2.8 4.4L2 5.6Z" fill="#c0244f"/>'), ev("valentine")),
    "ev_egg": ("Painted egg", pet('<ellipse cy="1" rx="5.5" ry="7" fill="#b9a8e8"/><path d="M-5.3-1Q-2.6-3 0-1T5.3-1M-5.3 3.5Q-2.6 1.5 0 3.5T5.3 3.5" stroke="#fff" stroke-width="1.2" fill="none"/>'
                                 '<g fill="#ffd166"><circle cx="-2.5" cy="-4" r=".9"/><circle cx="2.5" cy="-4" r=".9"/><circle cy="6.2" r=".9"/></g>'
                                 '<ellipse cx="-2" cy="-3" rx="1" ry="1.8" fill="#fff" fill-opacity=".4"/>'), ev("easter")),
    "ev_lamb": ("Little lamb", pet('<g fill="#f7f4ec" stroke="#a8987a" stroke-width=".6">' + "".join(f'<circle cx="{x}" cy="{y}" r="2.6"/>' for x, y in
                                  [(-4, -3), (0, -4.5), (4, -3), (-5, 1), (5, 1), (-3, 4), (3, 4), (0, 2)]) + '</g>'
                                  '<ellipse cy="0" rx="3.2" ry="3.8" fill="#4a3b32"/><ellipse cx="-3.8" cy="-1.2" rx="1.6" ry=".8" fill="#4a3b32" transform="rotate(-25 -3.8 -1.2)"/>'
                                  '<ellipse cx="3.8" cy="-1.2" rx="1.6" ry=".8" fill="#4a3b32" transform="rotate(25 3.8 -1.2)"/>'
                                  '<circle cx="-1.2" cy="-.5" r=".6" fill="#fff"/><circle cx="1.2" cy="-.5" r=".6" fill="#fff"/><ellipse cy="2" rx="1" ry=".6" fill="#ffb3c6"/>'), ev("eidadha")),
})
PARTS["background"].update({
    "ev_lanterns": ("Lantern night", '<rect width="64" height="64" fill="#1c2452"/><g fill="#fff"><circle cx="8" cy="30" r=".7"/><circle cx="56" cy="34" r=".8"/><circle cx="30" cy="4" r=".6"/></g>' + "".join(
        f'<path d="M{x} 0V{y - 4}" stroke="#d4a72c" stroke-width=".5"/><path d="M{x - 2.5} {y - 4}H{x + 2.5}L{x + 3.5} {y}L{x + 2.5} {y + 5}H{x - 2.5}L{x - 3.5} {y}Z" fill="#f5c542" opacity=".95"/>'
        f'<path d="M{x - 1.5} {y - 2.5}H{x + 1.5}L{x + 2} {y}L{x + 1.5} {y + 3.5}H{x - 1.5}L{x - 2} {y}Z" fill="#fff3b0"/><circle cx="{x}" cy="{y}" r="7" fill="#f5c542" opacity=".12"/>'
        for x, y in [(9, 14), (55, 11), (20, 6), (45, 20)]), ev("ramadan")),
    "ev_leaves": ("Leaf canopy", '<rect width="64" height="64" fill="#d8f0c8"/>' + "".join(
        f'<path transform="translate({x} {y}) rotate({a})" d="M0-6Q5 0 0 6Q-5 0 0-6Z" fill="{c}"/><path transform="translate({x} {y}) rotate({a})" d="M0-5V5" stroke="#1e5631" stroke-width=".4"/>'
        for x, y, a, c in [(6, 6, 30, "#4caf50"), (18, 2, -20, "#2e8b57"), (32, 5, 60, "#66bb6a"), (46, 3, 10, "#2e8b57"), (58, 8, -40, "#4caf50"),
                           (4, 22, 80, "#66bb6a"), (60, 24, -70, "#2e8b57"), (8, 50, 20, "#4caf50"), (57, 52, -30, "#66bb6a"), (52, 38, 45, "#4caf50")]), ev("earth")),
    "ev_digits": ("Glowing digits", '<rect width="64" height="64" fill="#0d1b2a"/><g font-family="monospace" font-weight="bold" text-anchor="middle">' + "".join(
        f'<text x="{x}" y="{y}" font-size="{s}" fill="#55acee" opacity="{o}">{d}</text>'
        for x, y, s, o, d in [(8, 12, 9, .9, 1), (24, 8, 6, .5, 2), (42, 13, 8, .8, 3), (57, 7, 6, .5, 4), (6, 30, 6, .5, 5),
                              (58, 28, 9, .9, 6), (10, 48, 8, .8, 7), (55, 48, 7, .6, 8), (30, 4, 5, .4, 9), (50, 60, 6, .5, 0), (14, 62, 6, .5, 3)]) + "</g>", ev("fibonacci")),
})

COLOR_SLOTS = {"background", "skin", "hair_color", "eye_color", "top_color"}
# editor tabs: (key, label, slots)
GROUPS = [("hair", "Hair", ["hair", "hair_color"]), ("brows", "Brows", ["brows"]), ("eyes", "Eyes", ["eyes", "eye_color"]),
          ("mouth", "Mouth", ["mouth"]), ("skin", "Skin", ["skin"]), ("face", "Face", ["face_shape", "face"]),
          ("clothes", "Clothes", ["top", "top_color"]), ("neck", "Neck", ["neck"]), ("earrings", "Earrings", ["earrings"]),
          ("glasses", "Glasses", ["glasses"]), ("hat", "Hat", ["hat"]), ("pet", "Pet", ["pet"]),
          ("background", "Background", ["background", "pattern"])]
# what each editor thumbnail zooms in on
FOCUS = {"brows": "16 14 32 32", "eyes": "17 17 30 30", "mouth": "20 23 24 24", "glasses": "13 11 38 38", "face": "12 14 40 40", "face_shape": "8 6 48 48",
         "earrings": "10 18 44 30", "neck": "14 32 36 32", "pet": "2 35 30 30", "top": "4 30 56 34"}


def item_svg(slot, key, size):
    """One wearable on its own, cropped close."""
    box = "7 -8 50 36" if key in ("ev_sunhat", "ev_jester") else {"hat": "14 -6 39 32", "neck": "21 42 22 22", "pet": "5 38 24 26"}.get(slot, "0 0 64 64")
    return f'<svg width="{size}" height="{size}" viewBox="{box}" aria-hidden="true">{PARTS[slot][key][1]}</svg>'
