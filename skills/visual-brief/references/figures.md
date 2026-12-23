# Figures in the kit

`assets/kit.js` defines `VB`. Every interactive figure takes its host first, always as the literal
string `"#id"`: `brief.py check` finds figures by it. The call draws into the host and adds its own controls. A page may use each of them more than once, with different ids.
`assets/example.html` shows them in use.

## Interactive figures

```js
VB.sequence("#seq", {
  label: "What the figure shows, for screen readers",
  actors: [{ icon: "person", name: "User" }, { icon: "server", name: "API" }],
  steps: [
    { from: 0, to: 1, text: "Send photo", note: "Longer sentence shown while this step plays." },
    { from: 1, to: 0, text: "Accepted", back: 1 },
  ],
});
```

`from` and `to` are actor positions. `back` draws a dashed reply, `bad` draws the step in red, and equal
`from` and `to` draw work an actor does alone. Three to five actors fit a phone; keep `text` under 12 letters
per gap crossed.

```js
VB.flow("#flow", { modes: [{
  name: "Before", say: "One sentence on what this mode shows.",
  nodes: [{ id: "u", icon: "app", x: 80, y: 110, name: "Browser" }, { id: "a", icon: "server", x: 310, y: 110, name: "API", bad: 1 }],
  edges: [{ from: "u", to: "a", n: 5, speed: 0.25, bad: 1, text: "Waiting" }],
}] });
```

The canvas is 620 by 230 (`w`, `h`). `n` is the number of moving dots and `speed` how fast they go: many slow
dots read as a queue, and `n: 0` shows an idle link. Two modes give a before and an after button.

```js
VB.wipe("#wipe", { before: svgString, after: svgString, start: 50 });
```

Both sides share one size and one layout. Put the words for "before" at the left edge and those for "after"
at the right edge, so both stay readable at the starting position.

```js
VB.whatif("#load", {
  unit: " s", max: 140,
  inputs: [{ id: "n", name: "Photos at once", min: 1, max: 20, value: 12 }],
  rows: (v) => [{ name: "Before", value: v.n * 7, bad: 1 }, { name: "After", value: 1 }],
});
```

Use a formula you can defend, and state it with its source in the caption.

```js
VB.timeline("#time", {
  from: 0, to: 10, step: 0.5, unit: " s", at: 3, name: "Time",
  lanes: [{ name: "Screen", spans: [{ a: 0, b: 8, text: "Waiting", bad: 1 }, { a: 8, b: 10, text: "Done" }] }],
});

VB.states("#states", {
  label: "States from accepted to done", start: "a",
  nodes: [{ id: "a", x: 90, y: 70, name: "Accepted" }, { id: "b", x: 320, y: 70, name: "Converting" }],
  edges: [{ from: "a", to: "b", event: "Pick up" }],
});
```

State edges run straight across or straight down, so give connected states the same `x` or the same `y`.
`shift` moves one edge aside when two states are linked both ways. The canvas is 620 by 270.

```js
VB.screens("#screens", {
  label: "Choosing a photo and uploading it",
  frames: [{ cursor: [300, 185], say: "Press the button.", body: svgString }],
});
```

`body` is drawn inside a 560 by 340 window whose title bar takes the top 40.

```js
VB.layers3d("#space", {
  label: "Screen, app and storage, and what connects them",
  layers: [{ name: "Screen", blocks: [{ x: 50, y: 70, name: "Browser" }] }, { name: "App", blocks: [{ x: 40, y: 80, name: "API", bad: 1 }] }],
  links: [{ x: 87, y: 107, below: 1 }],
});
```

The first layer is on top. A layer is 380 by 230 (`size`); `x` and `y` place a block's back left corner, and
`w`, `d` and `h` change its size. A link is a vertical post at `x`, `y` between layer `below - 1` and layer
`below`. Keep two to four layers with at most three blocks each, and keep block names short.

## Still figures

`VB.put("#id", html)` places a still figure, so `brief.py check` counts it. These functions return SVG text:

| Call | Result |
|---|---|
| `VB.svg(w, h, label, body)` | The wrapper, with its description |
| `VB.icon(name, x, y, width, color)` | `db`, `app`, `server`, `queue`, `file`, `photo`, `clock`, `gear`, `person`, `reader`, `lock`, `cert`, `safe` |
| `VB.text(x, y, string, { color, at, size })` | `at` is `start`, `middle` or `end`. Keep `size` at 16 or more |
| `VB.line(d, { color, w, dash, arrow })` | A path |
| `VB.box(x, y, w, h, { fill, color, dash })` | A rectangle |
| `VB.cross(x, y, r)`, `VB.tick(x, y, r)` | Wrong and right |
| `VB.dots(total, bad)` | One dot per item, with the first `bad` in red |

Text, names and labels are escaped, and an unknown icon name or a missing host throws. `body`, `before`, `after` and the argument of `VB.put` are markup: put
outside text into them only through `VB.text`.

Colors are `var(--ink)`, `var(--red)`, `var(--tint)`, `var(--soft)`, `var(--sub)` and `var(--bg)`. They follow
the theme, so do not write a fixed color.

## Layout

`.two` and `.three` are grids that become one column on a phone. `.steps` holds narrow frames, two to a row
on a phone. `.bad` and `.good` tint a panel. `.sub` is
small secondary text.

## Language

Set the control labels once, before the first figure:

```js
Object.assign(VB.words, { play: "...", pause: "...", prev: "...", next: "...", whole: "...", left: "...",
  right: "...", spread: "...", restart: "...", wipe: "..." });
```

For a page that is not in English, set `lang` on `<html>` and load a font for that script in the page head.
`kit.css` names Noto Sans JP first and falls back to the system font.

People who ask their system for less motion get still figures: nothing starts on its own.
