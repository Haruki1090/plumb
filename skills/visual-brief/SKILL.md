---
name: visual-brief
description: Load this first, before reading the task or the code, whenever asked to explain a task, change or incident visually, or to make an explainer or document about it ("setsumei shiryo wo tsukutte", "zu de setsumei shite"). One page led by figures (sequences, moving flows, 3D layers). Not for choosing between options (plumb:decision-brief) or short answers.
---

# A brief the reader understands by looking

Make one self-contained HTML page. The reader learns what is wrong, how it gets fixed and where the work
stands from the figures alone; the text names what each figure shows.

## 1. Collect the facts

Read the task, the pull request, the code and the measurements it cites. Write down what is measured, with
its time, and what is expected. Put an expected result on the page only with the word for "expected". Leave
out secret values, customer names and anything the reader has no access to.

## 2. Choose the scenes

Use these in this order and drop each one the task has no facts for:

| Scene | What the figure shows |
|---|---|
| Before and after | The two states side by side. This is the first thing on the page |
| What is wrong | One figure per problem |
| How the fix works | What moves where, in numbered order |
| Steps and current position | One frame per step, with the current step in red |
| Result or size | Measured numbers only |
| What to watch for | The right way next to the wrong way |

## 3. Choose a figure for each scene

Pick by the question the reader has. The calls and their arguments are in `references/figures.md`.

| The reader asks | Figure |
|---|---|
| What does it look like now, and after? | A still pair, or `VB.wipe` when both share one layout |
| Who sends what to whom, in which order? | `VB.sequence` |
| Where does it get stuck, and which way does it go? | `VB.flow` |
| Who is doing what at the same moment? | `VB.timeline` |
| Which action leads to which state? | `VB.states` |
| How much does it change when the load changes? | `VB.whatif`, with the formula and its source in the caption |
| What does the person click? | `VB.screens` |
| Which part sits in which layer, and what crosses them? | `VB.layers3d` |
| How many out of how many? | `VB.dots`, or bars |

- Use at most three figures that move or respond. The others stay still.
- The first view of every figure makes its point before anyone presses a button.
- Use 3D only when depth means something, such as layers or position. Never use it to compare numbers.
- When no figure fits, draw one with `VB.svg`, `VB.icon`, `VB.line` and `VB.text`.

## 4. Write the captions

Write in the reader's language, following `docs/writing.md`, or `docs/writing-ja.md` for Japanese. One or two
sentences go under a figure. Use words the reader already uses, keep engineering terms as they are, and do
not invent names. Black means the correct state, red means the problem or the current step, and gray means
not yet done; keep that meaning on the whole page. Set `VB.words` when the page is not in English.

## 5. Build, check, look

Start from `assets/example.html`: copy it to a working directory, replace its content, and keep the
`<!-- kit.css -->` and `<!-- kit.js -->` lines where they are. `$PLUMB` is the plugin root, two directories
above this file.

```
python3 "$PLUMB"/skills/visual-brief/scripts/brief.py build page.html out.html
python3 "$PLUMB"/skills/visual-brief/scripts/brief.py check out.html
```

`check` fails on a section with no figure, on too much prose per figure, and on more than three interactive
figures. Fix the page by turning text into a figure or deleting it. Do not move prose into an SVG to pass.

Then open the page at desktop width, at phone width (390 px) and in the dark theme. Press every control.
Look for clipped labels, overlapping text, sideways scrolling and console errors.

## 6. Hand it over

Publish it as a private artifact when the runtime has an artifact tool; otherwise give the file path. Sharing
it with anyone else is the owner's decision. Reply with the link, one sentence on what the page says, and
anything on it that is expected rather than measured.
