/* The "Pick your avatar" card on the main page. It sits in the seasonal cards' side column (themes.js)
   and looks like them; on smaller screens it is a tab too. Every animation plays once. */
(() => {
const card = document.querySelector(".av-mini"), tab = document.querySelector(".av-tab");
const swipe = card.querySelector(".av-swipe"), row = card.querySelector(".av-faces"), faces = [...swipe.querySelectorAll("svg")];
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

// one leaves over the card's edge while the other comes in from the opposite one; way: 1 = to the next, -1 = back
const TIME = {duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450, easing: "cubic-bezier(.4, 0, .2, 1)"};
const move = (e, from, to) => e.animate([{transform: `translateX(${from}px)`}, {transform: `translateX(${to}px)`}], TIME);

function showRow(r, way) {
  shown = (r + rows) % rows;
  const old = row.lastElementChild, four = document.createElement("div"), width = row.clientWidth;
  faces.slice(shown * ROW, shown * ROW + ROW).forEach((face, k) => {
    const b = document.createElement("button"), i = shown * ROW + k;
    b.type = "button"; b.dataset.i = i; b.ariaLabel = `Avatar ${i + 1}`; b.className = i === on ? "on" : "";
    b.append(face.cloneNode(true)); four.append(b);
  });
  row.append(four);
  if (old) { move(four, way * width, 0); move(old, 0, -way * width).onfinish = () => old.remove(); }
}
function choose(i) {
  if (i === on || !faces[i]) return;
  const way = Math.sign(i - on);
  on = i;
  if (Math.floor(i / ROW) !== shown || !row.children.length) showRow(Math.floor(i / ROW), way);
  row.querySelectorAll("[data-i]").forEach(b => b.classList.toggle("on", +b.dataset.i === i));
  tab.replaceChildren(faces[i].cloneNode(true), "Avatar");
}
function tap(i) {   // swiping moves the big avatar by itself; a tap jumps there, so slide it
  const old = on, way = Math.sign(i - old), width = swipe.clientWidth;
  if (!way) return;
  choose(i); jump(i);
  faces.forEach(f => f.getAnimations().forEach(a => a.cancel()));
  move(faces[i], way * width, 0); move(faces[old], (i - old) * width, (i - old - way) * width);
}

async function save(button) {
  button.disabled = true;
  const answer = await fetch(card.dataset.url, {method: "POST", headers: {"X-CSRFToken": card.dataset.csrf}, body: new URLSearchParams({starter: on})}).catch(() => null);
  if (answer?.status !== 204) { button.disabled = false; button.textContent = "Try again"; return; }
  document.cookie = "no_avatar_card=; path=/; max-age=0";
  const face = () => faces[on].cloneNode(true);
  document.querySelectorAll("nav .nb-initial").forEach(old => {   // the menu shows it right away
    const f = face(); f.setAttribute("width", old.style.width); f.setAttribute("height", old.style.height); f.classList.add("av-pop"); old.replaceWith(f);
  });
  card.querySelector("header span").textContent = "Looking good!";
  card.querySelector(".av-row").remove(); button.remove();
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
  else if (b.dataset.i) tap(+b.dataset.i);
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
