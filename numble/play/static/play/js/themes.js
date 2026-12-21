/* Seasonal and holiday looks. The server says what runs today (in #nb-events, first = the main one);
   this file paints it: colours, decorations, the side card on Home and Play, and the countdown. */
(() => {
const data = document.getElementById("nb-events");
const EV = data ? JSON.parse(data.textContent) : [];
if (!EV.length) return;

/* ---------- small seeded SVG drawings: snow, icicles, grass, sea, drips, bow, cobweb ---------- */
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const url = svg => `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
function capSvg(w, h, seed, clumps) {  // a soft pile of snow: rounded mounds on top, a few clumps hanging over the edge
  const r = rng(seed), base = h * .62; let blobs = "";
  const xs = []; for (let x = 0; x < w; x += 12 + r() * 8) xs.push(x); const step = w / xs.length;
  xs.forEach((_, i) => { const x = i * step, ry = h * (.24 + r() * .2); blobs += `<ellipse cx='${x}' cy='${base}' rx='${step * .85}' ry='${ry}'/>` + (i === 0 ? `<ellipse cx='${w}' cy='${base}' rx='${step * .85}' ry='${ry}'/>` : ""); });
  for (let i = 0; i < clumps; i++) blobs += `<ellipse cx='${6 + r() * (w - 12)}' cy='${base + h * .16}' rx='${3 + r() * 2}' ry='${h * (.12 + r() * .08)}'/>`;
  return url(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}' viewBox='0 0 ${w} ${h}' preserveAspectRatio='none'><defs><linearGradient id='s' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#ffffff'/><stop offset='.55' stop-color='#f3f8fc'/><stop offset='1' stop-color='#c9dcec'/></linearGradient></defs><g fill='url(#s)'><rect x='0' y='${base}' width='${w}' height='${clumps ? h * .2 : h - base}'/>${blobs}</g></svg>`);
}
function iceSvg(w, h, seed) {
  const r = rng(seed); let p = "";
  for (let x = 2; x < w - 2; x += 4 + r() * 6) { const len = h * (.3 + r() * .7), wd = 2 + r() * 2.5; p += `<path d='M${x} 0 L${x + wd} 0 L${x + wd * .5} ${len} Z'/>`; }
  return url(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}'><defs><linearGradient id='i' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#f2fbff' stop-opacity='.95'/><stop offset='1' stop-color='#a9d6f2' stop-opacity='.35'/></linearGradient></defs><g fill='url(#i)'>${p}</g></svg>`);
}
function grassSvg(w, h, seed) {  // soft rolling grass: smooth mounds in three greens with a few rounded blades
  const r = rng(seed), greens = ["#4b9a4f", "#66b35f", "#86c97a"]; let p = "";
  greens.forEach((c, k) => {
    const base = h * (.42 + k * .17), amp = h * .1, n = k + 2, f = r() * 6.28, top = x => base - amp * Math.sin(x / w * 6.283 * n + f);
    let d = `M0 ${h}`; for (let x = 0; x <= w; x += 3) d += ` L${x} ${top(x).toFixed(1)}`;
    p += `<path fill='${c}' d='${d} V${h} Z'/>`;
    for (let i = 0; i < 4; i++) { const x = 8 + (i + r() * .6) * (w - 16) / 4; for (const [lean, len] of [[-2.6, .22], [.4, .32], [3, .2]]) p += `<path d='M${x} ${top(x) + 2} q${lean * .2} ${-h * len * .7} ${lean} ${-h * len}' fill='none' stroke='${c}' stroke-width='1.7' stroke-linecap='round'/>`; }
  });
  return url(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}'>${p}</svg>`);
}
const bloom = (x, y, s, c) => `<g transform='translate(${x} ${y}) scale(${s})'><g fill='${c}'>${[0, 72, 144, 216, 288].map(a => `<ellipse cx='0' cy='-3.1' rx='2.3' ry='3' transform='rotate(${a})'/>`).join("")}</g><circle r='1.5' fill='#fff3b0'/></g>`;
const blossomSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='180' height='26'><path d='M0 5 C30 1 60 10 90 5 S150 1 180 5' fill='none' stroke='#9a6a5c' stroke-width='1.8'/><path d='M28 5 q6 8 14 9 M76 7 q-4 8 -12 10 M118 4 q6 9 15 10 M160 4 q-5 8 -11 9' fill='none' stroke='#9a6a5c' stroke-width='1.1' stroke-linecap='round'/><g fill='#a9cf8d'><ellipse cx='15' cy='7' rx='4' ry='1.9' transform='rotate(25 15 7)'/><ellipse cx='98' cy='9' rx='4' ry='1.9' transform='rotate(-30 98 9)'/><ellipse cx='142' cy='6' rx='4' ry='1.9' transform='rotate(30 142 6)'/></g>${bloom(43, 15, 1.25, "#f7a8c8")}${bloom(30, 6, .9, "#fbd0e0")}${bloom(63, 18, 1.05, "#fbd0e0")}${bloom(78, 7, 1.1, "#ee85b0")}${bloom(121, 5, .95, "#f7a8c8")}${bloom(134, 15, 1.3, "#fbd0e0")}${bloom(148, 14, .9, "#ee85b0")}${bloom(164, 5, 1.1, "#f7a8c8")}${bloom(5, 5, .9, "#ee85b0")}</svg>`);
const eggsSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='160' height='28'><path d='M0 3 Q40 11 80 3 T160 3' fill='none' stroke='#8e7cc3' stroke-width='1.2'/>${[[14, 5, "#ffe08a", "#e0a93a"], [40, 7, "#cdbff2", "#8e7cc3"], [66, 5, "#a8e6cf", "#4fae8a"], [94, 2, "#ffb7c5", "#d9748c"], [120, 0, "#ffe08a", "#e0a93a"], [146, 1, "#b9dcf7", "#5c9bc9"]].map(([x, y, c, k]) => `<g transform='translate(${x} ${y})'><path d='M0 0v3' stroke='#8e7cc3'/><ellipse cy='11' rx='6' ry='8' fill='${c}'/><path d='M-5.8 10 l2.9 -2.6 2.9 2.6 2.9 -2.6 2.9 2.6' fill='none' stroke='${k}' stroke-width='1.3' stroke-linejoin='round'/><path d='M-4.8 14.5 h9.6' stroke='${k}' stroke-width='1.1' stroke-dasharray='1.5 1.3'/></g>`).join("")}</svg>`);
const laceSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='64' height='9'>${["#ffe08a", "#cdbff2", "#a8e6cf", "#ffb7c5"].map((c, i) => `<circle cx='${8 + i * 16}' cy='9' r='8.4' fill='${c}'/>`).join("")}</svg>`);
const balloonSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='48' height='66' viewBox='0 0 48 66'><path d='M30 31 C33 42 20 42 17 50 S10 56 7 57' fill='none' stroke='#c98aa2' stroke-width='1.5' stroke-linecap='round'/><path d='M30 29 C15 18 14 8 19.5 4 C24 1 28.500 3.500 30 8 C31.500 3.500 36 1 40.500 4 C46 8 45 18 30 29 Z' fill='#e63970'/><path d='M27.500 32 L30 28.500 L32.500 32 Z' fill='#b81f50'/><path d='M19.500 12 C19 8.500 21 6.500 23.500 6.300' fill='none' stroke='#fff' stroke-width='2' stroke-linecap='round' opacity='.75'/><g fill='none' stroke='#ffd3e0' stroke-width='1.6' stroke-linecap='round'><path d='M7 57 C2 51 0 56 7 57 C1 60 3 64 7 57'/><path d='M7 57 L11 63'/></g><circle cx='7' cy='57' r='1.9' fill='#ffd3e0'/></svg>`);   // its string is tied at (7, 57)
function seaSvg(w, h, light) {  // water hanging under the header: deep top, wavy crest with foam
  const a = h * (light ? .62 : .5), amp = h * (light ? .14 : .2), crest = `C${w * .75} ${a + amp} ${w * .75} ${a - amp} ${w / 2} ${a} S${w * .25} ${a + amp} 0 ${a}`;
  return url(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}'><defs><linearGradient id='w' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='${light ? "#8fdcf7" : "#1ea0db"}'/><stop offset='1' stop-color='${light ? "#c5efff" : "#4fc3f7"}'/></linearGradient></defs><path d='M0 0 H${w} V${a} ${crest} Z' fill='url(#w)' opacity='${light ? .75 : 1}'/><path d='M${w} ${a} ${crest}' fill='none' stroke='#ffffff' stroke-width='${light ? 1.4 : 2}' stroke-linecap='round' opacity='.85'/></svg>`);
}
function dripSvg(w, h, seed) {
  const r = rng(seed); let d = `M0 0 H${w} V5`;
  for (let x = w; x > 0;) { const wd = 6 + r() * 10, len = 5 + r() * (h - 7); d += ` H${x - 2} Q${x - 2} ${len} ${x - wd / 2} ${len} Q${x - wd + 2} ${len} ${x - wd + 2} 5`; x -= wd + 3 + r() * 8; }
  return url(`<svg xmlns='http://www.w3.org/2000/svg' width='${w}' height='${h}'><path d='${d} H0 Z' fill='#ff7518'/></svg>`);
}
const bowSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='60' height='38' viewBox='0 0 60 38'><defs><linearGradient id='g' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#ff8a94'/><stop offset='.45' stop-color='#d62839'/><stop offset='1' stop-color='#8e1020'/></linearGradient></defs><path d='M27 22 L16 36 L21 36 L29 25 Z M33 22 L44 36 L39 36 L31 25 Z' fill='#b51d2e'/><path d='M30 19 C22 4 4 2 5 13 C6 23 22 24 30 19 Z' fill='url(#g)' stroke='#6e0c18'/><path d='M30 19 C38 4 56 2 55 13 C54 23 38 24 30 19 Z' fill='url(#g)' stroke='#6e0c18'/><path d='M12 11 C16 9 22 12 26 17 M48 11 C44 9 38 12 34 17' fill='none' stroke='#ffd0d4' stroke-width='1.4' opacity='.8'/><ellipse cx='30' cy='19.5' rx='5' ry='4.5' fill='url(#g)' stroke='#6e0c18'/></svg>`);
const webSvg = url(`<svg xmlns='http://www.w3.org/2000/svg' width='22' height='22'><g fill='none' stroke='#ddd' stroke-width='.6'><path d='M22 0 L0 22 M22 0 L8 22 M22 0 L0 8 M22 0 L15 22 M22 0 L0 15'/><path d='M16 0 Q16 6 22 6 M10 0 Q10 12 22 12 M4 0 Q4 18 22 18'/></g></svg>`);
const ART = {"--th-snow": capSvg(90, 16, 7, 0), "--th-cap": capSvg(80, 16, 9, 2), "--th-ice": iceSvg(54, 12, 3), "--th-grass": grassSvg(150, 20, 11), "--th-blossom": blossomSvg, "--th-eggs": eggsSvg, "--th-lace": laceSvg, "--th-balloon": balloonSvg,
             "--th-sea1": seaSvg(160, 26, false), "--th-sea2": seaSvg(230, 26, true), "--th-drip": dripSvg(110, 22, 5), "--th-bow": bowSvg, "--th-web": webSvg};
const pat = (ch, o) => ch ? url(`<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><text x='10' y='34' font-size='18' opacity='${o}'>${ch}</text><text x='70' y='94' font-size='13' opacity='${o}'>${ch}</text></svg>`) : "none";

/* ---------- each look ---------- */
const T = {
  winter:   {greet: "Happy winter!", accent: "#3b8fd9", hdr: "#e3f1fb", hdrText: "#1c3d5a", base: "#f1f8fd", bg: "linear-gradient(#f5fbff,#e1eef9)", p: "❄", po: .2,
             tiles: ["#9fd3f0","#3b8fd9","#d6eef9","#6fb3e0"], m: ["#e4f3fc","#b9dcf2","#86c0e6"], fx: "❄️", edge: "snow", parts: ["❄ ❅ ❆", "fall", 22], corner: "☃️", glow: "#bfe6ff", scene: "🌲⛄🌲", card: "frost", mark: "❄", logo: "snow"},
  spring:   {greet: "Hello spring!", accent: "#e0679a", hdr: "#fdeef4", hdrText: "#6b2a45", base: "#fbf7f5", bg: "linear-gradient(#fff8fb,#f1faed)", p: "🌸", po: .18,
             tiles: ["#f7a8c8","#8bc34a","#e0679a","#c5e1a5"], m: ["#fde7f0","#dcefcc","#f6c1d6"], fx: "🌸", edge: "blossom", parts: ["🌸 💮", "fall", 14], corner: "🦋", scene: "🌷🌼🐝🌷🌼", card: "stitch", mark: "🌸"},
  summer:   {greet: "Hello summer!", accent: "#f0a20f", accentText: "#3d2a00", hdr: "#fff4d1", hdrText: "#6b4a00", base: "#fffaf0", bg: "linear-gradient(#fffdf4,#e6f6fb)", p: "☀", po: .18,
             tiles: ["#ffd54f","#29b6f6","#f0a20f","#4dd0e1"], m: ["#fff3c2","#ffdd8a","#a8e3f5"], fx: "☀️", edge: "sea", parts: ["🫧", "rise", 10], corner: "☀️", glow: "#ffcc33", spin: true, scene: "🌴🏖️🐚🌴", card: "stitch", mark: "🐚",
             dk: {forceDark: true, accent: "#ffc94d", accentText: "#062a40", hdr: "linear-gradient(#0e6a8c,#0a4d6b)", hdrText: "#c9f3ff", base: "#062a40",   // dark mode = under the sea
                  bg: "repeating-linear-gradient(100deg, rgba(170,235,255,.045) 0 38px, transparent 38px 120px), linear-gradient(#0c5373, #073450 45%, #04192b)", p: "", m: ["#0f4a66","#0b3c57","#0a2f47"],
                  edge: "surface", parts: ["🫧 🫧 🫧 🐠 🐟", "rise", 14], corner: "🐳", spin: false, glow: "#7fe3ff", scene: "🪸🐠🐚🦀🪸"}},
  autumn:   {greet: "Happy autumn!", accent: "#c8641e", hdr: "#f8eadb", hdrText: "#5a2e0e", base: "#fbf3e9", bg: "linear-gradient(#fffaf3,#f4e6d4)", p: "🍂", po: .2,
             tiles: ["#e07b39","#a0522d","#e9b44c","#7c4a2d"], m: ["#fbe3c4","#f2c79a","#e8a882"], fx: "🍂", edge: "garland", gar: "🍁🍂🍃", parts: ["🍂 🍁 🍃", "fall", 14], corner: "🌰", scene: "🍄🍂🦔🍂🍄", card: "stitch", mark: "🍁"},
  newyear:  {greet: "Happy New Year!", accent: "#c9a227", accentText: "#1b1b3a", hdr: "#1b1b3a", hdrText: "#f4d97b", base: "#f7f3e6", bg: "linear-gradient(#fbf8ee,#efe9d6)", p: "✦", po: .2,
             tiles: ["#f4d97b","#c9a227","#8a8ad0","#f4d97b"], m: ["#f6ecc8","#e8d494","#d6caf0"], fx: "✨ 🥂 🎉", darkHdr: true, edge: "tinsel", parts: ["#f4d97b #ff6b9a #7fd3ff #b5ff8a", "fw", 9], corner: "🥂", scene: "🥂 ✨ 🥂", card: "gold", mark: "✦", logo: "glow", glow: "#f4d97b", stars: true},
  lunar:    {greet: "Happy Lunar New Year!", accent: "#c0392b", hdr: "#8f1d21", hdrText: "#f3d28b", base: "#fbf6ee", bg: "linear-gradient(#fbf6ee,#f5e9df)", p: "🏮", po: .12,
             tiles: ["#e9c46a","#c0392b","#e9c46a","#c0392b"], m: ["#f8ead3","#f1cfa8","#e9b0a4"], fx: "🧧", darkHdr: true, edge: "tinsel", hang: "🏮", hangGlow: "#ff7a4a", parts: ["✨", "twinkle", 12], corner: "🧧", glow: "#f3d28b", scene: "🧨🐉🧨", card: "gold", mark: "🧧"},
  valentine:{greet: "Happy Valentine's Day!", accent: "#e63970", hdr: "#ffe3ec", hdrText: "#7a1636", base: "#fff4f7", bg: "linear-gradient(#fff6f9,#ffe9f0)", p: "♥", po: .16,
             tiles: ["#ff8fab","#e63970","#ffc2d1","#e63970"], m: ["#ffe6ee","#ffcad8","#f7aec3"], fx: "💕", edge: "garland", gar: "💗💕💖", parts: ["💗 💕", "rise", 12], corner: "💌", scene: "🌹💝🌹", card: "stitch", mark: "♥"},
  ramadan:  {greet: "Ramadan Kareem", accent: "#d4a72c", accentText: "#14213d", hdr: "#14213d", hdrText: "#f5d68a", base: "#f2eff8", bg: "linear-gradient(#f6f4fb,#e9e4f5)", p: "✦", po: .2,
             tiles: ["#f5d68a","#3c4f7c","#d4a72c","#f5d68a"], m: ["#ece7f7","#dcd3ef","#f3e0aa"], fx: "🌙", darkHdr: true, edge: "arabesque", hang: "🏮", hangGlow: "#ffc84a", parts: ["✦ ✧ ⋆", "twinkle", 26], corner: "🌙", glow: "#f5d68a", scene: "🏮 🌙 🏮", card: "gold", mark: "✦", logo: "glow"},
  eidfitr:  {greet: "Eid Mubarak!", accent: "#1f9d6b", hdr: "#e4f5ec", hdrText: "#0f4d35", base: "#f6faf6", bg: "linear-gradient(#f7fcf9,#fbf4e2)", p: "✦", po: .2,
             tiles: ["#e0b84a","#1f9d6b","#e0b84a","#1f9d6b"], m: ["#e3f4ea","#f5e6b3","#c5e8d3"], fx: "🌟", edge: "bunting", flags: ["#1f9d6b","#e0b84a","#ffffff"], hang: "🌟", hangGlow: "#e0b84a", parts: ["✨ 🎊", "fall", 12], corner: "🌙", glow: "#e0b84a", scene: "🍬🎁🍬", card: "gold", mark: "🌟", stars: true},
  pi:       {greet: "Happy Pi Day!", accent: "#6b4fd8", hdr: "#efeaff", hdrText: "#33227a", base: "#f8f6ff", bg: "linear-gradient(#fbfaff,#eee9ff)", p: "π", po: .2,
             tiles: ["#6b4fd8","#b5a6f0","#6b4fd8","#b5a6f0"], m: ["#efeaff","#ddd3ff","#c8bbf5"], fx: "🥧", edge: "ruler", parts: ["3 1 4 1 5 9 2 6 π", "float", 16], corner: "🥧", scene: "📐🥧📏", card: "stitch", mark: "π"},
  fools:    {greet: "Happy April Fools' Day!", accent: "#2f80c4", hdr: "#f1f1f1", hdrText: "#222", base: "#fff", bg: "#fff", p: "", tiles: ["#e67e22","gray","#2ecc71","#2ecc71"],
             m: ["#fff3a8","#ffcf8a","#ffb0a0"], fx: "🤡", edge: "bunting", flags: ["#e74c3c","#f1c40f","#3498db","#2ecc71"], parts: ["🙃", "float", 4], corner: "🤡", scene: "🃏🎈🃏", card: "stitch", mark: "?"},
  easter:   {greet: "Happy Easter!", accent: "#8e7cc3", hdr: "#f3eeff", hdrText: "#463a75", base: "#fbfaf4", bg: "linear-gradient(#fffef6,#f1edff)", p: "🥚", po: .14,
             tiles: ["#ffe08a","#b8a9e8","#a8e6cf","#ffb7c5"], m: ["#fff6cf","#e4ddf7","#cdf0df"], fx: "🐣", edge: "eggs", parts: ["🦋", "float", 7], corner: "🐇", scene: "🌷🥚🐣🥚🌷", card: "stitch", mark: "🥚"},
  earth:    {greet: "Happy Earth Day!", accent: "#2e8b57", hdr: "#e3f4ea", hdrText: "#1c5435", base: "#f5fbf7", bg: "linear-gradient(#f6fcf8,#e5f2fa)", p: "🌱", po: .16,
             tiles: ["#2e8b57","#4fa3d9","#8bc34a","#2e8b57"], m: ["#e3f4ea","#d2eaf7","#dbf0c6"], fx: "🌱", edge: "grass", parts: ["🍃", "fall", 10], corner: "🌍", spin: true, scene: "🌳🌻🐞🌻🌳", card: "stitch", mark: "🌱"},
  eidadha:  {greet: "Eid al-Adha Mubarak!", accent: "#b8860b", hdr: "#f7f0dc", hdrText: "#5c4306", base: "#fdfaf2", bg: "linear-gradient(#fffdf6,#f2f7ec)", p: "✦", po: .2,
             tiles: ["#b8860b","#2e7d5b","#e9c46a","#2e7d5b"], m: ["#f7efd8","#e6f0dc","#efdc9f"], fx: "🌟", edge: "bunting", flags: ["#b8860b","#2e7d5b","#e9c46a"], hang: "⭐", hangGlow: "#e9c46a", parts: ["✨", "twinkle", 14], corner: "🌙", glow: "#e9c46a", scene: "🐑🌴🐑", card: "gold", mark: "✦", stars: true, dk: {parts: null}},
  halloween:{greet: "Happy Halloween!", accent: "#ff7518", accentText: "#111", hdr: "#161616", hdrText: "#ff9a4d", base: "#151317", bg: "linear-gradient(#141414,#1e1824)", p: "🦇", po: .12,
             tiles: ["#ff7518","#6a1b9a","#ff7518","#3a3a3a"], m: ["#3a2a1f","#56331a","#45204f"], fx: "🦇", forceDark: true, edge: "drip", hang: "🕷️", hangBob: true, parts: ["🦇", "fly", 6], corner: "🌕", glow: "#fff3c4", scene: "🎃🪦👻🪦🎃", card: "web", mark: "🕸", logo: "glow"},
  hanukkah: {greet: "Happy Hanukkah!", accent: "#1f5fbf", hdr: "#e6eefb", hdrText: "#173f7a", base: "#f6f9fe", bg: "linear-gradient(#f9fbff,#eaf0fb)", p: "✦", po: .18,
             tiles: ["#1f5fbf","#c0c8d6","#1f5fbf","#c0c8d6"], m: ["#e8effb","#d4dff4","#c3d3ef"], fx: "✨", edge: "garland", gar: "🔹⚪✨", parts: ["✨", "twinkle", 16], corner: "🕯️", glow: "#ffd98a", scene: "🍩🕯️🎁🕯️🍩", card: "stitch", mark: "✦"},
  christmas:{greet: "Merry Christmas!", accent: "#2f8f4e", hdr: "#b3202c", hdrText: "#fff", snow: "#7db4e0", base: "#f1f8fd", bg: "linear-gradient(#f5fbff,#e1eef9)", p: "❄", po: .2,   // winter's snow, dressed up
             tiles: ["#c62828","#2f8f4e","#6fb3e0","#f2c94c"], m: ["#fbe0de","#ddefe2","#cfe6f7"], fx: "🎁", darkHdr: true, edge: "snow", bulbs: ["#ffd84d","#4dd2ff","#7dff6b","#ff6b6b"], parts: ["❄ ❅ ❆", "fall", 22], corner: "⭐", glow: "#ffe066",
             scene: "🎁🎄⛄🎄🎁", card: "frost", mark: "🎄", logo: "snow", dk: {hdr: "#7d1822", snow: "#dcecf8", link: "#9fd3f0", dkBg: "radial-gradient(120% 70% at 50% 0%, #2c4d6b, #1e3549 75%)", dkBase: "#1e3549", dkCard: "#274259"}},
  birthday: {greet: "Happy birthday, Numble!", accent: "#3a9bdc", hdr: "#fff4cc", hdrText: "#5a4500", base: "#fffdf5", bg: "linear-gradient(#fffdf5,#eef7ff)", p: "🎈", po: .12,
             tiles: ["#3a9bdc","#ffd166","#5fd3a8","#ff8a65"], m: ["#fff4cc","#d8ecfb","#d5f5e8"], fx: "🎈", edge: "bunting", flags: ["#3a9bdc","#ffd166","#5fd3a8","#ff8a65"], hang: "🎈", hangBob: true, parts: ["🎊", "fall", 8], corner: "🎂", scene: "🎁🎂🎁", card: "stitch", mark: "🎂"},
  fibonacci:{greet: "Happy Fibonacci Day!", accent: "#2f80c4", hdr: "#f1f1f1", hdrText: "#222", base: "#fff", bg: "#fff", p: "", tiles: ["#2ecc71","#e67e22","gray","#2ecc71"],
             m: ["#fff3a8","#ffcf8a","#ffb0a0"], fx: "🔢", edge: "ruler", parts: ["1 1 2 3 5 8 13 21", "float", 9], corner: "🌀", scene: "", card: "", mark: "🌀"},
};

const html = document.documentElement, mix = (a, p, b) => `color-mix(in srgb, ${a} ${p}%, ${b})`;
const cookie = name => (document.cookie.match("(^|; )" + name + "=([^;]*)") || [])[2];
const setCookie = (name, value) => document.cookie = `${name}=${value}; path=/; max-age=31536000`;
let dark = false;   // the player's own dark-mode setting, read on each apply
const look = ev => { const t = {...T[ev.key], ...ev}; return dark && t.dk ? {...t, ...t.dk} : t; };   // some looks change in dark mode

/* contrast helpers: move a colour toward black or white until text on it (or it on a background) reads at 4.5:1 */
const rgb = h => h === "gray" ? [128, 128, 128] : [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const lum = c => c.map(x => (x /= 255) <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
const ratio = (a, b) => (Math.max(lum(a), lum(b)) + .05) / (Math.min(lum(a), lum(b)) + .05);
const blend = (a, p, b) => a.map((x, i) => x * p + b[i] * (1 - p));
const hexOf = c => "#" + c.map(x => Math.round(x).toString(16).padStart(2, "0")).join("");
function readable(c, other) {
  let a = typeof c === "string" ? rgb(c) : c; const b = rgb(other), to = lum(b) > .3 ? [0, 0, 0] : [255, 255, 255];
  for (let i = 0; i < 30 && ratio(a, b) < 4.6; i++) a = blend(a, .9, to);
  return hexOf(a);
}

/* light or dark palette for one look; dark ones are tinted by the look instead of plain grey */
function pal(t) {
  const d = dark || t.forceDark, keepHdr = t.darkHdr || t.forceDark, accentText = t.accentText || "#ffffff";
  const base = d && !t.forceDark ? t.dkBase || mix(t.accent, 12, "#121418") : t.base;
  const stops = (d ? (t.dkBg || "") + (t.dkBase || "") : "").match(/#[0-9a-f]{6}/gi) || [], lightest = stops.sort((a, b) => lum(rgb(b)) - lum(rgb(a)))[0] || "#2a2e35";
  return {
    accent: readable(t.accent, accentText), accentText,   // buttons and chips keep their text readable
    hdr: d && !keepHdr ? mix(t.accent, 24, "#111418") : t.hdr, hdrText: d && !keepHdr ? mix(t.accent, 38, "#f3f3f3") : t.hdrText,
    base, bg: d && !t.forceDark ? t.dkBg || `radial-gradient(120% 70% at 50% 0%, ${mix(t.accent, 18, "#15181d")}, #0e1013 75%)` : t.bg,
    pat: pat(t.p, d ? .1 : (t.po || .2)), card: d ? t.dkCard || mix(t.accent, 9, "#1b1e23") : "rgba(255,255,255,.9)",
    panel: d ? t.dkCard || mix(t.accent, 9, "#1b1e23") : mix(t.accent, 5, "#eceef1"),   // solid grey cards: badges, profile, history
    link: readable(t.link || t.accent, d ? lightest : "#e4e6ea"),   // checked against the lightest part of the page
    m: d && !t.forceDark ? [t.tiles[0], t.tiles[2], t.tiles[1]].map(c => readable(blend(rgb(c), .6, [22, 24, 28]), "#f1f1f1")) : t.m,   // the look's own colours, deepened
    toggler: d ? "brightness(1.8)" : keepHdr ? "invert(1)" : "none",
  };
}
const cssVars = (t, p) => ({"--th-accent": p.accent, "--th-accent-dark": mix(p.accent, 72, "black"), "--th-accent-text": p.accentText, "--th-hdr": p.hdr, "--th-hdr-text": p.hdrText,
  "--th-bg": p.bg, "--th-pat": p.pat, "--th-card": p.card, "--th-panel": p.panel, "--th-link": p.link, "--th-t1": t.tiles[0], "--th-t2": t.tiles[1], "--th-t3": t.tiles[2], "--th-t4": t.tiles[3],
  "--th-m1": p.m[0], "--th-m2": p.m[1], "--th-m3": p.m[2], "--th-toggler": p.toggler, "--th-glow": t.glow || "transparent", "--th-mark": `"${t.mark || ""}"`});

const rnd = (a, b) => a + Math.random() * (b - a);
const pick = s => { const a = s.split(" "); return a[Math.floor(Math.random() * a.length)]; };
// empty boxes to share things that twinkle: one animation per group instead of one each
const groups = (parent, n, secs) => [...Array(n)].map((_, i) => { const g = document.createElement("div"); g.style.animationDelay = `${-i * secs / n}s`; return parent.appendChild(g); });
const el = (cls, parent, tagName = "div") => { const e = document.createElement(tagName); e.className = cls + " th-x"; if (parent) parent.appendChild(e); return e; };

function stringEdge(t) {  // fairy lights, bunting or a garland strung under the header
  const edge = el("th-edge"), n = 34, pts = [...Array(n)].map((_, i) => [i / (n - 1) * 100, 3 + 9 * Math.abs(Math.sin(i * Math.PI / 6))]);
  edge.style.cssText = "height:26px;margin-bottom:-26px";
  edge.innerHTML = `<svg viewBox="0 0 100 26" preserveAspectRatio="none"><polyline points="${pts.map(p => p.join(",")).join(" ")}" fill="none" stroke="${t.edge === "lights" ? "#2b2b2b" : "rgba(90,70,40,.6)"}" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg>`;
  const blink = t.edge === "lights" && groups(edge, 3, 3.2);
  pts.forEach(([x, y], i) => {
    const s = document.createElement("span");
    if (t.edge === "lights") { const c = t.bulbs[i % t.bulbs.length]; s.className = "th-bulb"; s.style.cssText = `left:${x}%;top:${y + 2}px;background:${c};box-shadow:0 0 9px 2px ${c}`; }
    else if (t.edge === "bunting") { s.className = "th-flag"; s.style.cssText = `left:${x}%;top:${y}px;background:${t.flags[i % t.flags.length]}`; }
    else { s.className = "th-gar"; s.style.cssText = `left:${x}%;top:${y - 4}px;transform:rotate(${rnd(-25, 25)}deg)`; s.textContent = [...t.gar][i % [...t.gar].length]; }
    (blink ? blink[i % 3] : edge).appendChild(s);
  });
  return edge;
}

/* a night sky under the header in dark mode, leaving out every star that would sit behind text, tiles or cards */
function stars(within) {
  const sky = el("th-sky", document.body), top = document.querySelector("nav.header-bg").getBoundingClientRect().bottom + scrollY, taken = [];
  const twinkle = groups(sky, 3, 4), width = innerWidth; addEventListener("resize", () => innerWidth !== width && sky.remove());   // the text has moved
  const walk = document.createTreeWalker(document.querySelector("main"), NodeFilter.SHOW_TEXT), range = document.createRange();
  for (let n; (n = walk.nextNode());) if (n.textContent.trim()) { range.selectNodeContents(n); taken.push(...range.getClientRects()); }
  document.querySelectorAll("main :is(.btn_, .card, .shadow, input, img, svg)").forEach(e => taken.push(e.getBoundingClientRect()));
  for (let i = 0; i < Math.min(160, innerWidth / 6); i++) {
    const x = within(rnd(1, 99)) * innerWidth / 100, y = top + 14 + 250 * Math.random() ** 1.6, big = Math.random() < .18;
    if (taken.some(r => x > r.left - 14 && x < r.right + 14 && y - scrollY > r.top - 12 && y - scrollY < r.bottom + 12)) continue;
    const s = document.createElement("i"); if (big) s.className = "big";
    s.style.cssText = `left:${x / innerWidth * 100}%;top:${y}px;--s:${big ? rnd(7, 12) : rnd(1.5, 3)}px`;
    twinkle[i % 3].appendChild(s);
  }
}

/* decorations for one look; half: undefined = whole page, "a" = left side of a blend, "b" = right side */
function decorate(t, gamePage, half) {
  const nav = document.querySelector("nav.header-bg"), footer = document.querySelector(".footer");
  if (!nav) return;
  const lo = half === "b" ? 52 : 0, hi = half === "a" ? 48 : 100, within = x => lo + x / 100 * (hi - lo);
  const tag = e => { if (half) e.classList.add("th-half-" + half); return e; };
  const edge = ["lights", "bunting", "garland"].includes(t.edge) ? stringEdge(t) : t.edge ? el("th-edge th-edge-" + t.edge) : null;
  if (edge) {
    tag(edge);
    if (half) { edge.style.cssText += ";position:absolute;left:0;right:0;top:100%;margin-bottom:0"; nav.appendChild(edge); } else nav.after(edge);
  }
  if (t.edge === "snow" && t.bulbs && !half) nav.after(stringEdge({...t, edge: "lights"}));   // fairy lights under the snow
  if (t.hang) {
    const hang = tag(el("th-hang", nav)), count = gamePage || half ? 4 : 7;
    for (let i = 0; i < count; i++) {
      const h = document.createElement("div"); h.className = "th-h" + (t.hangGlow ? " glow" : "") + (t.hangBob ? " bob" : "");
      const x = gamePage && !half ? (i % 2 ? rnd(88, 98) : rnd(2, 12)) : within(6 + i / (count - 1) * 88);
      h.style.cssText = `left:${x}%;animation-delay:${-rnd(0, 3)}s;--th-hglow:${t.hangGlow || "transparent"}`;
      h.innerHTML = `<i style="height:${rnd(14, 50)}px"></i><span>${t.hang}</span>`;
      hang.appendChild(h);
    }
  }
  if (t.corner && !half) { const c = el("th-corner" + (t.spin ? " spin" : ""), nav, "span"); c.textContent = t.corner; }
  if (footer && t.scene) { const s = tag(el("th-scene", footer)); s.textContent = t.scene; if (half) s.style.left = half === "a" ? "36%" : "66%"; }
  if (footer && ["snow", "grass", "blossom", "eggs"].includes(t.edge)) tag(el("th-fedge " + t.edge, footer));
  if (t.stars && dark) stars(within);
  if (t.parts) {
    const box = document.querySelector(".th-parts") || el("th-parts", document.body);
    const [chars, anim, n] = t.parts, count = Math.round(n * (gamePage ? .45 : 1) * (half ? .6 : 1));
    for (let i = 0; i < count; i++) {
      const p = document.createElement("span"); p.className = "th-p";
      const dur = anim === "fly" ? rnd(12, 20) : anim === "twinkle" ? rnd(2, 5) : anim === "fw" ? rnd(2.4, 3.8) : anim === "float" ? rnd(4, 8) : rnd(9, 18);
      const x = half ? within(rnd(0, 100)) : gamePage ? (Math.random() < .5 ? rnd(1, 12) : rnd(88, 99)) : rnd(0, 98);   // keep clear of the game
      let style = `left:${anim === "fly" ? 0 : x}%;top:${["twinkle", "fw", "float", "fly"].includes(anim) ? rnd(8, gamePage ? 30 : 80) + "%" : 0};opacity:${rnd(.5, .9)};`;
      if (anim === "fw") {  // a firework: a ring of glowing dots that grows and fades
        p.classList.add("th-fw"); const c = pick(chars), r = rnd(26, 46);
        style += `box-shadow:${[...Array(16)].map((_, k) => `${Math.cos(k / 16 * 6.283) * r}px ${Math.sin(k / 16 * 6.283) * r}px 0 1.6px ${k % 3 ? c : "#fff"}`).join(",")};`;
      } else { p.textContent = pick(chars); style += `font-size:${rnd(11, 22)}px;color:${t.snow || t.accent};`; }
      p.style.cssText = style + `animation:th-p-${anim} ${dur}s ${anim === "fw" ? "ease-out" : "linear"} ${-rnd(0, dur)}s infinite`;
      box.appendChild(p);
    }
  }
}

/* the event cards, at the side on Home and Play; on phones one small tab that opens them */
const until = ev => Math.max(0, Date.parse(ev.start + "T00:00:00Z") - Date.now());
function countdown(ev) { const s = until(ev) / 1000; return [Math.floor(s / 86400), Math.floor(s / 3600) % 24, Math.floor(s / 60) % 60]; }
function sideCard(ts) {
  if (!ts[0].cards) return;
  const minis = ts.map(t => {
    const p = pal(t), vars = `--c-hdr:${p.hdr};--c-text:${p.hdrText};--c-accent:${p.accent};--c-accent-text:${p.accentText};--c-pat:${p.pat}`.replace(/"/g, "&quot;");
    const [d, h, m] = countdown(t), title = t.phase === "before" ? `${t.name} ${d ? `in ${d} day${d === 1 ? "" : "s"}` : "tomorrow"}` : location.pathname === "/" ? t.greet : t.name;
    const body = t.phase === "before" ? `<div class="th-cd" data-start="${t.start}"><span><b>${d}</b>days</span><span><b>${h}</b>hrs</span><span><b>${m}</b>min</span></div><div class="th-meta"><span>Challenge opens</span><span>${t.starts}</span></div>`
               : t.guest ? `<a class="th-join" href="${t.signup}">Sign up to join</a>`
               : t.earned ? `<div class="th-done">✓ Unlocked! It's yours to keep</div>`
               : t.phase === "after" ? `<div class="th-done">Challenge ended at ${t.have}/${t.need} · the look stays ${t.left} more day${t.left === 1 ? "" : "s"}</div>`
               : `<div class="th-bigbar"><i style="width:${Math.max(t.have / t.need * 100, 4)}%"></i></div><div class="th-meta"><span>${t.have}/${t.need}</span><span>ends ${t.ends}</span></div>`;
    return `<div class="th-mini" data-key="${t.key}" style="${vars}"><header>${t.emoji} ${title}<button title="Hide seasonal challenges" aria-label="Hide seasonal challenges">×</button></header>
      <div class="th-rw">${t.art}<div><b>${t.item}</b><small>${t.goal}</small></div></div>${body}</div>`;
  }).join("");
  const tab = (t => { const p = pal(t);
    return `<div class="th-tab" style="--c-hdr:${p.hdr};--c-text:${p.hdrText}"><span>${t.emoji}</span>${t.phase === "before" ? countdown(t)[0] + "d" : t.guest ? "🎁" : t.earned || t.phase === "after" ? "✓" : t.have + "/" + t.need}${ts.length > 1 ? `<small>+${ts.length - 1}</small>` : ""}</div>`; })(ts[0]);
  document.body.insertAdjacentHTML("beforeend", `<aside class="th-side th-x">${tab}${minis}</aside>`);
  const side = document.querySelector(".th-side");
  side.querySelector(".th-tab").onclick = () => side.classList.toggle("open");
  side.querySelectorAll(".th-mini button").forEach(b => b.onclick = e => { e.stopPropagation(); setCookie("no_event_cards", "1"); side.remove(); cardsMoved(); });
  if (ts.length > 1) side.querySelectorAll(".th-mini header").forEach(h => {   // tap a card to wear that look
    h.title = "Use this look"; h.onclick = () => { setCookie("theme_look", h.parentElement.dataset.key); setCookie("theme_blend", ""); apply(); };
  });
}

function apply() {
  const sw = document.getElementById("nb-dark");
  dark = sw ? sw.checked : html.getAttribute("data-bs-theme") === "dark";
  document.querySelectorAll(".th-x").forEach(e => e.remove());
  ["data-theme", "data-skin", "data-edge", "data-card", "data-logo"].forEach(a => html.removeAttribute(a));
  const chosen = cookie("theme_look"), all = EV.map(look);
  const ts = [...all.filter(t => t.key === chosen), ...all.filter(t => t.key !== chosen)], A = ts[0], pa = pal(A);
  const blend = cookie("theme_blend") && ts.length > 1, B = ts[1], gamePage = !!document.querySelector(".numbers-row");
  html.setAttribute("data-bs-theme", dark || A.forceDark ? "dark" : "light");
  html.setAttribute("data-theme", A.key); html.setAttribute("data-skin", A.key); html.setAttribute("data-edge", A.edge || "");
  if (A.card) html.setAttribute("data-card", A.card);
  if (A.logo) html.setAttribute("data-logo", A.logo);
  const v = {...ART, ...cssVars(A, pa)};
  if (blend) {  // A on the left, B on the right, a neutral middle where they meet
    const pb = pal(B), mid = mix(mix(pa.hdr, 50, pb.hdr), 62, dark ? "#2a2c31" : "#9a9a9a"), midBg = mix(mix(pa.base, 50, pb.base), 60, dark ? "#16181c" : "#f4f3f1");
    Object.assign(v, {"--th-hdr": `linear-gradient(90deg, ${pa.hdr} 0 24%, ${mid} 50%, ${pb.hdr} 76% 100%)`, "--th-nav-text": pb.hdrText, "--th-toggler": pb.toggler,
      "--th-bg": `linear-gradient(90deg, ${pa.base}, ${midBg} 50%, ${pb.base})`, "--th-pat": "none", "--th-t3": B.tiles[2], "--th-t4": B.tiles[3], "--th-m2": mix(pa.m[1], 50, pb.m[1]), "--th-m3": pb.m[2]});
    for (const [half, p] of [["a", pa], ["b", pb]]) { const d = el("th-half-" + half); d.style.cssText = `position:fixed;inset:0;z-index:0;pointer-events:none;background:${p.pat}`; document.body.prepend(d); }
  } else html.style.removeProperty("--th-nav-text");
  for (const [k, val] of Object.entries(v)) html.style.setProperty(k, val);
  if (blend) { decorate(A, gamePage, "a"); decorate(B, gamePage, "b"); } else decorate(A, gamePage);
  sideCard(ts);
  cardsMoved();
}
function cardsMoved() { document.dispatchEvent(new Event("nb-cards")); }   // the avatar card shares the column

apply();
window.nbThemes = apply;   // settings switches (dark mode, blend) re-apply
setInterval(() => document.querySelectorAll(".th-cd").forEach(cd =>   // keep the countdown ticking
  countdown({start: cd.dataset.start}).forEach((n, i) => cd.querySelectorAll("b")[i].textContent = n)), 30000);
})();
