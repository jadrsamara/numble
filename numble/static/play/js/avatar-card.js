/* The "Pick your avatar" card on the main page. It sits in the seasonal cards' side column (themes.js)
   and looks like them; on smaller screens it is a tab too. Every animation plays once. */
(() => {
const card = document.querySelector(".av-mini"), tab = document.querySelector(".av-tab");
const swipe = card.querySelector(".av-swipe"), row = card.querySelector(".av-row"), faces = [...swipe.querySelectorAll("svg")];
const ROW = 4, rows = Math.ceil(faces.length / ROW);
let on = -1, shown = 0;

// join the seasonal cards' column, or start one; themes.js rebuilds its own when a setting changes
function mount() {
  let side = document.querySelector(".th-side");
  if (!side) { side = document.createElement("aside"); side.className = "th-side"; document.body.append(side); }
  side.append(tab, card); tab.hidden = card.hidden = false;
  jump(Math.max(on, 0));   // a moved box forgets where it was scrolled to
}
const jump = i => { swipe.scrollLeft = i * swipe.clientWidth; };
function play(e, name) { e.classList.remove(name); void e.offsetWidth; e.classList.add(name); }

function showRow(r, way) {
  shown = (r + rows) % rows;
  row.innerHTML = `<button type="button" data-row="-1" aria-label="Previous row">‹</button><button type="button" data-row="1" aria-label="Next row">›</button>`;
  faces.slice(shown * ROW, shown * ROW + ROW).forEach((face, k) => {
    const b = document.createElement("button"), i = shown * ROW + k;
    b.type = "button"; b.dataset.i = i; b.ariaLabel = `Avatar ${i + 1}`; b.className = i === on ? "on" : ""; b.style.setProperty("--k", way < 0 ? ROW - 1 - k : k);
    b.append(face.cloneNode(true)); row.lastChild.before(b);
  });
  if (way) play(row, way > 0 ? "next" : "prev");
}
function choose(i) {
  if (i === on || !faces[i]) return;
  const way = Math.sign(Math.floor(i / ROW) - shown);
  on = i;
  if (way || !row.children.length) showRow(Math.floor(i / ROW), way);
  row.querySelectorAll("[data-i]").forEach(b => b.classList.toggle("on", +b.dataset.i === i));
  play(faces[i], "av-pop");
  tab.replaceChildren(faces[i].cloneNode(true), "Avatar");
}
async function save(button) {
  button.disabled = true;
  const answer = await fetch(card.dataset.url, {method: "POST", headers: {"X-CSRFToken": card.dataset.csrf}, body: new URLSearchParams({starter: on})}).catch(() => null);
  if (answer?.status !== 204) { button.disabled = false; button.textContent = "Try again"; return; }
  document.cookie = "no_avatar_card=; path=/; max-age=0";
  const face = () => { const f = faces[on].cloneNode(true); f.classList.remove("av-pop"); return f; };
  document.querySelectorAll("nav .nb-initial").forEach(old => {   // the menu shows it right away
    const f = face(); f.setAttribute("width", old.style.width); f.setAttribute("height", old.style.height); f.classList.add("av-pop"); old.replaceWith(f);
  });
  card.querySelector("header span").textContent = "Looking good!";
  row.remove(); button.remove();
  swipe.className = "av-saved"; swipe.replaceChildren(face(), "Avatar saved");
  swipe.firstChild.classList.add("av-pop");
  for (let i = 0; i < 16; i++) {   // a little confetti
    const bit = document.createElement("i"), turn = i / 16 * 6.28;
    bit.style.cssText = `--x:${Math.cos(turn) * (50 + i % 3 * 22)}px;--y:${Math.sin(turn) * (34 + i % 4 * 9)}px;background:${["#ffd84d", "#2ecc71", "#e67e22", "#4dd2ff"][i % 4]}`;
    swipe.append(bit);
  }
}
function close() {
  document.cookie = "no_avatar_card=1; path=/; max-age=31536000";
  card.classList.add("bye"); tab.classList.add("bye");
  document.removeEventListener("nb-cards", mount);
  setTimeout(() => { card.remove(); tab.remove(); }, 300);
}

tab.onclick = () => { card.classList.toggle("open"); jump(on); };
swipe.onscroll = () => { if (swipe.clientWidth && swipe.className === "av-swipe") choose(Math.round(swipe.scrollLeft / swipe.clientWidth)); };
card.onclick = e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.row) showRow(shown + +b.dataset.row, +b.dataset.row);
  else if (b.dataset.i) { choose(+b.dataset.i); jump(on); }
  else if ("use" in b.dataset) save(b);
  else if ("edit" in b.dataset) location.href = `${card.dataset.url}?starter=${on}`;
  else close();
};
document.addEventListener("nb-cards", mount);
choose(Math.floor(Math.random() * faces.length));
mount();
card.classList.add("hello"); tab.classList.add("hello");
setTimeout(() => { card.classList.remove("hello"); tab.classList.remove("hello"); }, 2200);
})();
