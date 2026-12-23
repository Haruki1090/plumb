const VB = (() => {
  const I = "var(--ink)", R = "var(--red)", B = "var(--bg)", G = "var(--tint)";
  const words = { play: "Play", pause: "Pause", prev: "Back", next: "Next", whole: "Show all", left: "Turn left", right: "Turn right", spread: "Spread the layers", restart: "Start over", wipe: "Slide to compare" };
  const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
  const fail = (why) => { throw new Error("VB: " + why); };
  const $ = (t) => document.querySelector(t) || fail(`nothing on the page matches ${t}`);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const make = (tag, cls, html = "") => Object.assign(document.createElement(tag), { className: cls, innerHTML: html });
  const button = (text, on) => { const b = make("button", "", esc(text)); b.type = "button"; b.addEventListener("click", on); return b; };

  const symbols = `
<symbol id="vb-db" viewBox="0 0 120 150"><path d="M4 24v102c0 12 25 20 56 20s56-8 56-20V24" fill="${G}" stroke="currentColor" stroke-width="4"/><path d="M4 60c0 12 25 20 56 20s56-8 56-20M4 94c0 12 25 20 56 20s56-8 56-20" fill="none" stroke="currentColor" stroke-width="4"/><ellipse cx="60" cy="24" rx="56" ry="20" fill="${B}" stroke="currentColor" stroke-width="4"/></symbol>
<symbol id="vb-app" viewBox="0 0 140 110"><rect x="3" y="3" width="134" height="104" rx="6" fill="${B}" stroke="currentColor" stroke-width="4"/><path d="M3 27h134" stroke="currentColor" stroke-width="4"/><circle cx="16" cy="15" r="4" fill="currentColor"/><circle cx="29" cy="15" r="4" fill="currentColor"/><rect x="14" y="38" width="34" height="58" fill="${G}"/><path d="M60 46h62M60 64h62M60 82h38" stroke="${G}" stroke-width="9"/></symbol>
<symbol id="vb-server" viewBox="0 0 120 120">${[3, 43, 83].map((y) => `<rect x="3" y="${y}" width="114" height="34" rx="4" fill="${B}" stroke="currentColor" stroke-width="4"/><circle cx="20" cy="${y + 17}" r="5" fill="currentColor"/><path d="M58 ${y + 17}h44" stroke="${G}" stroke-width="9"/>`).join("")}</symbol>
<symbol id="vb-queue" viewBox="0 0 150 70"><path d="M3 3v64M147 3v64" stroke="currentColor" stroke-width="5"/>${[14, 56, 98].map((x) => `<rect x="${x}" y="14" width="36" height="42" fill="${G}" stroke="currentColor" stroke-width="4"/>`).join("")}</symbol>
<symbol id="vb-file" viewBox="0 0 80 100"><path d="M4 4h50l22 22v70H4z" fill="${B}" stroke="currentColor" stroke-width="4"/><path d="M54 4v22h22M18 46h44M18 62h44M18 78h26" fill="none" stroke="currentColor" stroke-width="4"/></symbol>
<symbol id="vb-photo" viewBox="0 0 110 84"><rect x="3" y="3" width="104" height="78" fill="${B}" stroke="currentColor" stroke-width="4"/><circle cx="78" cy="26" r="9" fill="currentColor"/><path d="M10 74 40 36l22 26 12-13 24 25z" fill="currentColor"/></symbol>
<symbol id="vb-clock" viewBox="0 0 100 100"><circle cx="50" cy="50" r="45" fill="${B}" stroke="currentColor" stroke-width="6"/><path d="M50 22v30l20 12" fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round"/></symbol>
<symbol id="vb-gear" viewBox="0 0 100 100"><g stroke="currentColor" stroke-width="15">${[0, 45, 90, 135].map((a) => `<path d="M50 5v90" transform="rotate(${a} 50 50)"/>`).join("")}</g><circle cx="50" cy="50" r="31" fill="currentColor"/><circle cx="50" cy="50" r="13" fill="${B}"/></symbol>
<symbol id="vb-person" viewBox="0 0 90 100"><circle cx="45" cy="26" r="20" fill="currentColor"/><path d="M6 100c0-33 15-50 39-50s39 17 39 50z" fill="currentColor"/></symbol>
<symbol id="vb-reader" viewBox="0 0 120 100"><circle cx="44" cy="26" r="18" fill="currentColor"/><path d="M8 100c0-32 14-48 36-48s36 16 36 48z" fill="currentColor"/><path d="M84 52 70 74" stroke="currentColor" stroke-width="9" stroke-linecap="round"/><circle cx="94" cy="34" r="19" fill="${B}" stroke="currentColor" stroke-width="5"/></symbol>
<symbol id="vb-lock" viewBox="0 0 40 50"><path d="M10 24V14a10 10 0 0 1 20 0v10" fill="none" stroke="currentColor" stroke-width="5"/><rect x="3" y="22" width="34" height="26" rx="4" fill="currentColor"/></symbol>
<symbol id="vb-cert" viewBox="0 0 60 70"><rect x="3" y="3" width="54" height="46" fill="${B}" stroke="currentColor" stroke-width="4"/><path d="M13 16h34M13 27h22" stroke="currentColor" stroke-width="4"/><path d="M38 44v22l7-6 7 6V44z" fill="${R}"/><circle cx="45" cy="42" r="10" fill="${R}"/></symbol>
<symbol id="vb-safe" viewBox="0 0 110 90"><path d="M20 82v8M90 82v8" stroke="currentColor" stroke-width="10"/><rect x="3" y="3" width="104" height="80" rx="6" fill="${G}" stroke="currentColor" stroke-width="4"/><circle cx="55" cy="43" r="22" fill="${B}" stroke="currentColor" stroke-width="4"/><path d="M55 25v36M37 43h36" stroke="currentColor" stroke-width="4"/></symbol>
${[["", I], ["-r", R]].map(([k, c]) => `<marker id="vb-arrow${k}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4.6" markerHeight="4.6" orient="auto"><path d="M0 0 10 5 0 10z" style="fill:${c}"/></marker>`).join("")}`;
  const holder = make("div", "", `<svg width="0" height="0" aria-hidden="true"><defs>${symbols}</defs></svg>`);
  holder.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
  document.body.prepend(holder);

  const ratio = { db: 150 / 120, app: 110 / 140, server: 1, queue: 70 / 150, file: 100 / 80, photo: 84 / 110, clock: 1, gear: 1, person: 100 / 90, reader: 100 / 120, lock: 50 / 40, cert: 70 / 60, safe: 90 / 110 };
  const DASH = 'stroke-dasharray="11 8"';
  const svg = (w, h, label, body) => `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(label)}">${body}</svg>`;
  const icon = (id, x, y, w, color = I) => !Object.hasOwn(ratio, id) ? fail(`no icon named ${id}`) : `<use href="#vb-${id}" x="${x}" y="${y}" width="${w}" height="${w * ratio[id]}" style="color:${color}"/>`;
  const text = (x, y, s, { color = I, at = "start", size = 20 } = {}) => `<text x="${x}" y="${y}" text-anchor="${at}" style="fill:${color};font-size:${size}px">${esc(s)}</text>`;
  const line = (d, { color = I, w = 5, dash = false, arrow = false } = {}) => `<path d="${d}" fill="none" stroke="${color}" stroke-width="${w}" ${dash ? DASH : ""} ${arrow ? `marker-end="url(#vb-arrow${color === R ? "-r" : ""})"` : ""}/>`;
  const box = (x, y, w, h, { fill = B, color = I, dash = false } = {}) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" stroke="${color}" stroke-width="3" ${dash ? DASH : ""}/>`;
  const cross = (x, y, r = 12) => line(`M${x - r} ${y - r}l${2 * r} ${2 * r}M${x + r} ${y - r}l${-2 * r} ${2 * r}`, { color: R, w: 7 });
  const tick = (x, y, r = 20) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${I}"/>${line(`M${x - r * 0.45} ${y}l${r * 0.35} ${r * 0.4} ${r * 0.6}-${r * 0.75}`, { color: B, w: r / 4 })}`;
  const dots = (n, bad = 0, cols = 64) => svg(cols * 10 + 8, Math.ceil(n / cols) * 10 + 4, `${bad} / ${n}`, Array.from({ length: n }, (_, i) => `<circle cx="${9 + (i % cols) * 10}" cy="${7 + Math.floor(i / cols) * 10}" r="3.6" fill="${i < bad ? R : I}"/>`).join(""));

  const player = (host, count, show, ms = 1500, first = -1) => {
    let at = first, timer = 0;
    const bar = make("div", "controls"), num = make("output", "");
    const stop = () => { clearInterval(timer); timer = 0; play.textContent = words.play; };
    const go = (k) => { at = Math.max(first, Math.min(count - 1, k)); show(at); num.textContent = at < 0 ? words.whole : `${at + 1} / ${count}`; prev.disabled = at === first; next.disabled = at === count - 1; };
    const play = button(words.play, () => {
      if (timer) return stop();
      go(at >= count - 1 ? Math.max(0, first) : at + 1); play.textContent = words.pause;
      timer = setInterval(() => (at >= count - 1 ? stop() : go(at + 1)), ms);
    });
    const prev = button(words.prev, () => { stop(); go(at - 1); }), next = button(words.next, () => { stop(); go(at + 1); });
    bar.append(play, prev, next, num); host.append(bar); go(first);
  };
  const glide = (ms, draw, done = () => {}) => {
    let live = true;
    if (calm) { draw(1); done(); return () => {}; }
    const t0 = performance.now();
    const tickFrame = (t) => { if (!live) return; const k = Math.min(1, (t - t0) / ms); draw(k); k < 1 ? requestAnimationFrame(tickFrame) : done(); };
    requestAnimationFrame(tickFrame);
    return () => (live = false);
  };

  const sequence = (target, { label, actors, steps }) => {
    const host = $(target), W = actors.length * 160, X = (i) => 80 + i * 160, Y = (i) => 150 + i * 54, H = Y(steps.length) - 10;
    const body = actors.map((a, i) => line(`M${X(i)} 112V${H}`, { color: G, w: 4 }) + icon(a.icon, X(i) - 27, 62 - 54 * ratio[a.icon], 54) + text(X(i), 94, a.name, { at: "middle", size: 18 })).join("")
      + steps.map((s, i) => {
        const a = X(s.from), b = X(s.to), y = Y(i), o = { color: s.bad ? R : I, w: 4, dash: s.back, arrow: true };
        const self = s.from === s.to, last = s.from === actors.length - 1;
        return `<g data-i="${i}">${self ? line(last ? `M${a} ${y - 14}h-34v24h28` : `M${a} ${y - 14}h34v24h-28`, o) + text(last ? a - 44 : a + 44, y + 5, s.text, { color: o.color, size: 17, at: last ? "end" : "start" })
          : line(`M${a + (b > a ? 4 : -4)} ${y}H${b + (b > a ? -7 : 7)}`, o) + text((a + b) / 2, y - 10, s.text, { at: "middle", color: o.color, size: 17 })}</g>`;
      }).join("") + `<circle r="9" fill="${R}" opacity="0"/>`;
    const pic = make("div", "scroll", svg(W, H, label, body)), say = make("p", "say");
    say.setAttribute("aria-live", "polite"); host.append(pic);
    const groups = [...pic.querySelectorAll("g[data-i]")], ball = pic.querySelector("svg>circle:last-child"); let halt = () => {};
    player(host, steps.length, (k) => {
      groups.forEach((g, i) => (g.style.opacity = k < 0 || i === k ? 1 : i < k ? 0.5 : 0.12));
      say.textContent = k < 0 ? "" : steps[k].note || steps[k].text; halt(); ball.setAttribute("opacity", 0);
      if (k >= 0 && steps[k].from !== steps[k].to) {
        const a = X(steps[k].from), b = X(steps[k].to);
        halt = glide(650, (t) => { ball.setAttribute("opacity", 1); ball.setAttribute("cy", Y(k)); ball.setAttribute("cx", a + (b - a) * t); }, () => ball.setAttribute("opacity", 0));
      }
    }, 1700);
    host.append(say);
  };

  const flow = (target, { w = 620, h = 230, modes }) => {
    const host = $(target), pic = make("div", "drawn"), bar = make("div", "controls"), say = make("p", "say");
    let mode, run = !calm, seen = false, ticking = false, t = 0.35, last = 0, balls = [];
    const pick = (i) => {
      mode = modes[i]; const at = Object.fromEntries(mode.nodes.map((n) => [n.id, n])), size = (n) => n.w || 84;
      const ends = (e) => { const a = at[e.from], b = at[e.to], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, room = Math.min(1, Math.max(0, d - 24) / ((size(a) + size(b)) / 2 + 24)), pa = (size(a) / 2 + 10) * room, pb = (size(b) / 2 + 14) * room; return [a.x + (dx / d) * pa, a.y + (dy / d) * pa, b.x - (dx / d) * pb, b.y - (dy / d) * pb]; };
      pic.innerHTML = svg(w, h, mode.say, mode.edges.map((e) => { const [x1, y1, x2, y2] = ends(e); return line(`M${x1} ${y1}L${x2} ${y2}`, { color: e.bad ? R : I, w: 3, dash: e.bad, arrow: true }) + (e.text ? text((x1 + x2) / 2, (y1 + y2) / 2 - 16, e.text, { at: "middle", size: 16, color: e.bad ? R : I }) : ""); }).join("")
        + mode.nodes.map((n) => icon(n.icon, n.x - size(n) / 2, n.y - (size(n) * ratio[n.icon]) / 2, size(n), n.bad ? R : I) + text(n.x, n.y + (size(n) * ratio[n.icon]) / 2 + 26, n.name, { at: "middle", size: 18, color: n.bad ? R : I })).join(""));
      balls = mode.edges.flatMap((e) => Array.from({ length: e.n ?? 3 }, (_, k) => { const c = document.createElementNS("http://www.w3.org/2000/svg", "circle"); c.setAttribute("r", 8); c.style.fill = e.bad ? R : I; pic.firstChild.append(c); return { c, e, p: ends(e), off: k / (e.n ?? 3) }; }));
      say.textContent = mode.say; [...bar.children].forEach((b, k) => k < modes.length && b.setAttribute("aria-pressed", k === i)); place();
    };
    const place = () => balls.forEach(({ c, e, p, off }) => { const k = (off + t * (e.speed ?? 1)) % 1; c.setAttribute("cx", p[0] + (p[2] - p[0]) * k); c.setAttribute("cy", p[1] + (p[3] - p[1]) * k); });
    const frame = (now) => { ticking = run && seen; if (!ticking) return; t += Math.min(50, now - last) / 2600; last = now; place(); requestAnimationFrame(frame); };
    const wake = () => { if (run && seen && !ticking) { ticking = true; last = performance.now(); requestAnimationFrame(frame); } };
    if (modes.length > 1) modes.forEach((m, i) => bar.append(button(m.name, () => pick(i))));
    const toggle = button(run ? words.pause : words.play, () => { run = !run; toggle.textContent = run ? words.pause : words.play; wake(); });
    host.append(pic, bar, say); pick(0); bar.append(toggle);
    new IntersectionObserver((es) => { seen = es.at(-1).isIntersecting; wake(); }).observe(host);
  };

  const wipe = (target, { before, after, start = 50 }) => {
    const host = $(target), pic = make("div", "wipe", `<div>${after}</div><div>${before}</div><i></i>`), bar = make("div", "controls", `<label><span>${esc(words.wipe)}</span><input type="range" min="0" max="100" value="${start}"></label>`);
    pic.children[1].style.clipPath = "inset(0 calc(100% - var(--cut)) 0 0)";
    const set = (v) => pic.style.setProperty("--cut", v + "%");
    bar.querySelector("input").addEventListener("input", (e) => set(e.target.value)); set(start); host.append(pic, bar);
  };

  const whatif = (target, { inputs, rows, unit = "", max }) => {
    const host = $(target), bars = make("div", "bars"), bar = make("div", "controls"), v = {};
    const draw = () => {
      const r = rows(v), top = max || Math.max(...r.map((x) => x.value), 1);
      bars.innerHTML = r.map((x) => `<div><span>${esc(x.name)}</span><i class="${x.bad ? "r" : ""}" style="width:${Math.max(0.5, (x.value / top) * 100)}%"></i><b>${esc(x.value)}${esc(unit)}</b></div>`).join("");
    };
    inputs.forEach((n) => {
      v[n.id] = n.value; const l = make("label", "", `<span>${esc(n.name)}</span><input type="range" min="${n.min}" max="${n.max}" value="${n.value}"><output>${n.value}${esc(n.unit || "")}</output>`);
      l.children[1].addEventListener("input", (e) => { v[n.id] = +e.target.value; l.children[2].textContent = e.target.value + (n.unit || ""); draw(); }); bar.append(l);
    });
    host.append(bars, bar); draw();
  };

  const timeline = (target, { from, to, step = 1, unit = "", at, lanes, name }) => {
    const host = $(target), pct = (x) => ((x - from) / (to - from)) * 100;
    const grid = make("div", "lanes", lanes.map((l) => `<div><b>${esc(l.name)}</b><div class="t">${l.spans.map((s) => `<span class="${s.bad ? "r" : ""}" data-a="${s.a}" data-b="${s.b}" style="left:${pct(s.a)}%;width:${pct(s.b) - pct(s.a)}%">${esc(s.text)}</span>`).join("")}<u></u></div></div>`).join(""));
    const bar = make("div", "controls", `<label><span>${esc(name)}</span><input type="range" min="${from}" max="${to}" step="${step}" value="${at}"><output></output></label>`), say = make("p", "say");
    const set = (v) => {
      bar.querySelector("output").textContent = v + unit; const on = [];
      grid.querySelectorAll("u").forEach((u) => (u.style.left = pct(v) + "%"));
      grid.querySelectorAll("span").forEach((s) => { const hit = v >= +s.dataset.a && v < +s.dataset.b; s.classList.toggle("o", !hit); if (hit) on.push(`${s.closest(".lanes>div").firstChild.textContent}: ${s.textContent}`); });
      say.textContent = on.join(" / ");
    };
    bar.querySelector("input").addEventListener("input", (e) => set(+e.target.value)); host.append(grid, bar, say); set(at);
  };

  const states = (target, { w = 620, h = 270, label, nodes, edges, start }) => {
    const host = $(target), pic = make("div", "drawn"), bar = make("div", "controls"), at = Object.fromEntries(nodes.map((n) => [n.id, n])), say = make("p", "say");
    say.setAttribute("aria-live", "polite");
    let now = start, from = null;
    const draw = () => {
      say.textContent = at[now].name;
      pic.innerHTML = svg(w, h, label, edges.map((e) => {
        const a = at[e.from], b = at[e.to], vertical = a.x === b.x, s = e.shift || 0, on = from === e;
        const d = vertical ? `M${a.x + s} ${a.y + (b.y > a.y ? 32 : -32)}V${b.y + (b.y > a.y ? -36 : 36)}` : `M${a.x + (b.x > a.x ? 72 : -72)} ${a.y + s}H${b.x + (b.x > a.x ? -76 : 76)}`;
        return line(d, { color: e.bad ? R : I, w: on ? 6 : 4, dash: e.bad, arrow: true }) + (vertical ? text(a.x + s + (s < 0 ? -12 : 12), (a.y + b.y) / 2 + 6, e.event, { size: 16, at: s < 0 ? "end" : "start", color: e.bad ? R : I }) : text((a.x + b.x) / 2, a.y + s - 12, e.event, { size: 16, at: "middle", color: e.bad ? R : I }));
      }).join("") + nodes.map((n) => { const on = n.id === now, c = n.bad ? R : I; return `<rect x="${n.x - 72}" y="${n.y - 30}" width="144" height="60" rx="30" fill="${on ? c : B}" stroke="${c}" stroke-width="4"/>` + text(n.x, n.y + 7, n.name, { at: "middle", size: 18, color: on ? B : c }); }).join(""));
      bar.replaceChildren(...edges.filter((e) => e.from === now).map((e) => button(e.event, () => { from = e; now = e.to; draw(); refocus(); })), button(words.restart, () => { from = null; now = start; draw(); refocus(); }));
    };
    const refocus = () => bar.querySelector("button").focus();
    host.append(pic, bar, say); draw();
  };

  const screens = (target, { w = 560, h = 340, label, frames }) => {
    const host = $(target), pic = make("div", ""), say = make("p", "say"); let was = frames[0].cursor;
    say.setAttribute("aria-live", "polite"); host.append(pic);
    const pointer = `<path class="ptr" d="M0 0v34l9-8 6 14 8-4-6-13h12z" fill="${R}" stroke="${B}" stroke-width="2"/>`;
    player(host, frames.length, (k) => {
      const f = frames[k], a = was, b = f.cursor; was = b;
      pic.innerHTML = svg(w, h, label, box(2, 2, w - 4, h - 4) + line(`M2 40H${w - 2}`, { w: 3 }) + `<circle cx="22" cy="21" r="6" fill="${I}"/><circle cx="42" cy="21" r="6" fill="${I}"/>` + f.body + pointer);
      const p = pic.querySelector(".ptr"); glide(500, (t) => p.setAttribute("transform", `translate(${a[0] + (b[0] - a[0]) * t} ${a[1] + (b[1] - a[1]) * t})`));
      say.textContent = f.say;
    }, 1600, 0);
    host.append(say);
  };

  const cuboid = (x, y, z, w, d, h, fill, side) => {
    const f = (W, H, t, c) => `<div class="f" style="width:${W}px;height:${H}px;transform:${t};background:${c}"></div>`;
    return `<div style="transform:translate3d(${x}px,${y}px,${z}px)">${f(w, d, "none", side)}${f(w, h, `translate3d(0,0,${h}px) rotateX(-90deg)`, side)}${f(d, h, `translate3d(0,0,${h}px) rotateZ(90deg) rotateX(-90deg)`, side)}${f(w, h, `translate3d(0,${d}px,${h}px) rotateX(-90deg)`, side)}${f(d, h, `translate3d(${w}px,0,${h}px) rotateZ(90deg) rotateX(-90deg)`, side)}${f(w, d, `translateZ(${h}px)`, fill)}</div>`;
  };
  const layers3d = (target, { label, layers, links = [], size = [380, 230], gap = 125, turn = -38, tilt = 62 }) => {
    const host = $(target), [W, D] = size, n = layers.length, space = make("div", "space"), world = make("div", "world"), names = make("div", "names");
    space.setAttribute("role", "img"); space.setAttribute("aria-label", label);
    const pin = (x, y, z, i) => `<s data-pin="${i}" style="transform:translate3d(${x}px,${y}px,${z}px)"></s>`;
    const tags = [];
    world.innerHTML = layers.map((l, i) => `<div style="transform:translate3d(${-W / 2}px,${-D / 2}px,calc(${n - 1 - i - (n - 1) / 2}*var(--gap)))">${cuboid(0, 0, -8, W, D, 8, "color-mix(in srgb,var(--bg) 62%,transparent)", G)}${l.blocks.map((b) => { const w = b.w || 74, d = b.d || 74, h = b.h || 34; tags.push(b); return cuboid(b.x, b.y, 0, w, d, h, b.bad ? R : G, b.bad ? R : I) + pin(b.x + w / 2, b.y + d / 2, h, tags.length - 1); }).join("")}${[[0, 0], [W, 0], [W, D], [0, D]].map(([x, y]) => pin(x, y, 0, "layer" + i)).join("")}</div>`).join("")
      + links.map((k) => `<div style="transform:translate3d(${k.x - W / 2}px,${k.y - D / 2}px,calc(${n - 1 - k.below - (n - 1) / 2 + 1}*var(--gap) - 8px))">${["", "rotateZ(90deg) "].map((r) => `<div style="width:8px;height:calc(var(--gap) - 8px);transform:${r}rotateX(-90deg) translateX(-4px);background:${k.bad ? R : I}"></div>`).join("")}</div>`).join("");
    names.innerHTML = tags.map((b) => `<b class="${b.bad ? "r" : ""}">${esc(b.name)}</b>`).join("") + layers.map((l) => `<b class="layer">${esc(l.name)}</b>`).join("");
    let rz = turn, rx = tilt, g = gap, grab = null, aim = turn, halt = () => {};
    const set = () => {
      const a = (rx * Math.PI) / 180, wide = Math.hypot(W, D), tall = wide * Math.cos(a) + (g * (n - 1) + 90) * Math.sin(a);
      const zoom = Math.min(1.3, (space.clientWidth - 90) / (wide * 1.12), (space.clientHeight - 30) / (tall * 1.08));
      for (const [k, v] of [["--rz", rz + "deg"], ["--rx", rx + "deg"], ["--gap", g + "px"], ["--zoom", Math.max(0.2, zoom)]]) world.style.setProperty(k, v);
      const o = space.getBoundingClientRect(), at = (q) => [...world.querySelectorAll(`[data-pin="${q}"]`)].map((e) => { const c = e.getBoundingClientRect(); return [c.x - o.x, c.y - o.y]; });
      const put = (e, x, y) => { const w = e.offsetWidth / 2 + 2; e.style.left = Math.max(w, Math.min(o.width - w, x)) + "px"; e.style.top = Math.max(e.offsetHeight + 2, y) + "px"; };
      const placed = [];
      tags.map((_, i) => [names.children[i], ...at(i)[0]]).sort((p, q) => q[2] - p[2]).forEach(([e, x, y]) => {
        const w = e.offsetWidth, h = e.offsetHeight; let bottom = y - 4;
        for (const p of placed) if (Math.abs(p.x - x) < (p.w + w) / 2 && bottom > p.top && bottom - h < p.top + h) bottom = p.top - 2;
        put(e, x, bottom); placed.push({ x, w, top: bottom - h });
      });
      layers.forEach((_, i) => { const e = names.children[tags.length + i], [x, y] = at("layer" + i).sort((p, q) => p[0] - q[0])[0]; put(e, x - e.offsetWidth / 2 - 6, y + e.offsetHeight / 2); });
    };
    space.addEventListener("pointerdown", (e) => { halt(); grab = [e.clientX, e.clientY, rz, rx]; space.setPointerCapture(e.pointerId); });
    space.addEventListener("pointermove", (e) => { if (!grab) return; aim = rz = grab[2] - (e.clientX - grab[0]) * 0.4; if (e.pointerType === "mouse") rx = Math.max(35, Math.min(80, grab[3] - (e.clientY - grab[1]) * 0.3)); set(); });
    for (const e of ["pointerup", "pointercancel"]) space.addEventListener(e, () => (grab = null));
    const turnBy = (d) => { const a = rz; aim += d; halt(); halt = glide(350, (k) => { rz = a + (aim - a) * k; set(); }); };
    const bar = make("div", "controls"); bar.append(button(words.left, () => turnBy(30)), button(words.right, () => turnBy(-30)));
    const l = make("label", "", `<span>${esc(words.spread)}</span><input type="range" min="60" max="220" value="${g}">`); l.children[1].addEventListener("input", (e) => { g = +e.target.value; set(); }); bar.append(l);
    space.append(world, names); host.append(space, bar); set(); new ResizeObserver(set).observe(space); document.fonts?.ready.then(set);
  };

  const put = (target, html) => ($(target).innerHTML = html);

  return { words, put, svg, icon, text, line, box, cross, tick, dots, sequence, flow, wipe, whatif, timeline, states, screens, layers3d };
})();
