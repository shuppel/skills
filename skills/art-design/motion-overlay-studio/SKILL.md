---
name: "motion-overlay-studio"
description: "Configure a brand once, then make branded transparent video overlays (⅓ panels, full-screen, transitions, pop-art, three.js 3D) as WebM/ProRes from scripts or transcripts."
---

# Motion overlay studio (configurable brand)

Animated, transparent overlays for narrated videos, in **any** brand. The narrator talks over them, and they're cut into the edit on top of the speaker. Each clip is built from the motion kit, rendered frame by frame, and delivered as a video file with transparency, with a note on where it goes in the narration. This skill has the same capabilities as the branded version. The only difference is that the brand is configured first.

## 0. Configure the brand (first, before any clip)

After setting up the kit (section 1), check whether a brand is already configured:

- If `brands/` holds a brand other than `product-punks` and `_template`, or the user names one, run `python3 tools/brand.py use <slug>`. Read `brands/<slug>/profile.md` and confirm in one line ("Using Acme: orange/blue, Inter, WebM").
- Otherwise run the setup below. Use AskUserQuestion when it's available; otherwise ask in one short message. Ask for things the user must supply in the same turn.

**Setup questions**

1. **Brand name** and **logo file**:
   - A horizontal logo works best (about 3.5:1 or narrower). Also ask for a square mark if they have one.
   - A PNG with transparency is ideal. Convert SVG to PNG at a height of about 400 px before saving.
   - No logo is fine: generate a clean wordmark PNG from the brand name in the display font.
2. **Two accent colors** (hex) and what each one *means*. Primary (`--pink` slot): the subject, emphasis, the "hot" thing. Secondary (`--cyan` slot): the counterpart, data, structure. A third highlight color is optional.
   - If the user gives only a vibe, propose a palette, for example "steampunk: brass #C8963E, patina teal #4FB3A9, highlight cream #E8D9A8, warm dark cards #1E1712→#120D09".
   - Check that both accents stand out against the dark cards.
3. **Fonts:** keep the bundled Inter Display + Inter, or have the user upload display and text font files (.otf, .ttf or .woff2). Ask whether headlines are uppercase.
4. **Card and background tone** (default dark navy) and **ink color** (default near-white). Dark cards are what keep the overlays readable over any footage; keep them dark unless the user insists.
5. **Recurring characters or symbols:** the defaults are a human avatar (secondary color) and a robot (primary color). The user might instead want, say, customer and product, or student and teacher. Ask what the two roles are and pick fitting icons from `assets/icons.js`.
6. **Output defaults:**
   - Video editor: Premiere or Final Cut get ProRes 4444; Resolve, OBS and web get WebM; both is fine.
   - Frame rate: 24, 25 or 30 (pass `--fps`).
   - The kit renders 1920×1080 only; tell the user if they ask for vertical.
7. **Formats they like or dislike**, and the series topic (it shapes the visual vocabulary).

**Apply the answers**

```bash
python3 tools/brand.py new --name "<Name>" --primary "#…" --secondary "#…" [--highlight "#…"] --logo <logo.png> \
  [--mark <mark.png>] [--display-font <file>] [--text-font <file>] [--case uppercase|none] [--card "#…,#…"] [--ink "#…"] [--mute "#…"]
```

Then write `brands/<slug>/profile.md` with every answer: the meaning of each color, the roles and icons, editor and format, fps, liked formats, topic, and the clip numbering start.

**Prove the brand before building real clips.**

1. Render stills of `clips/_starter-2d.html`, `clips/_starter-3d.html`, and one example from each format the user likes, with `tools/preview.py --sheet`.
2. Check that logo width, headline fit and contrast work.
   - A wide logo can collide with titles. Set `--logo-max-w` in the clip or use the mark.
   - Wide display fonts overflow fixed slots, so use `fitText`.
3. Show the sheet to the user.
4. Zip the kit with the new brand and send it to them. They attach that zip next time and setup is skipped.

**Brand rules for every clip:** the primary accent marks the subject and emphasis (the `<em>` word in headlines). The secondary accent marks the counterpart, data and progress. The highlight color is rare. Keep the role→color mapping identical across all clips.

## Series conventions

- Number clips in order and keep a running placement guide.
- Default to ⅓ panels (top, left, right), full-screen overlays, transitions, pop-art and 3D. Avoid ⅔ layouts unless the user asks; they compete with the speaker.
- When the user gives a transcript, recommend which clips to make, build them, and give placement by starting words.
- **Lengths:** transitions about 6 s, pops 4–6 s, panels and overlays 8–26 s, matched to the narration length.

## 1. Set up the kit (every session)

The toolkit is a zip, `motion-kit-v*.zip`, that the user attaches. A skill can't carry files, so the kit is required.

1. Look for the zip in the uploads folder and in the working directory. Copy it into a new empty folder, unzip it, and work inside `motion-kit/`.
2. If no kit is attached, ask the user to attach it. Don't rebuild it from memory; the fonts, icons and three.js live in it.
3. Check the tools: `python3 -c "import playwright, PIL"` and `ffmpeg -hide_banner -encoders | grep -E "libvpx-vp9|prores_ks"`. Don't run `playwright install`, because the browser is preinstalled.
4. Read `README.md`. Before writing a new clip, open the example closest to the requested format.

## 2. Intake: what to ask, what to decide

- **Inputs:** the script excerpt the clip should match, plus the format if the user names one. If no format is named, choose it (see the table) and say which one in a line.
- **Batch mode:** for a whole transcript, propose a set of clips and build them. Return a placement guide that names the transcript words each clip starts on (for example, starts at "So here's a use case…"). Timestamps don't survive edits; words do.
- **The narrator talks over these clips.** Show ideas with icons, diagrams, motion and short labels. Never put the narration on screen as sentences. Use a headline of 2–6 words, plus chips and labels.

## 3. Formats (1920×1080, 24 fps, transparent outside the panel)

| Format | Geometry | Use for |
|---|---|---|
| **Top ⅓ band** | Black→transparent gradient down to y≈444. Four cards 420×196 at x 68/512/956/1400, top ≈110; progress track at y 322 | Sequences and comparisons of 3–4 items (GUI→TUI→CLI→Agent) |
| **Left ⅓** | Gradient panel 0–~800px; content x 64–600 | A narrative or process beside the speaker |
| **Right ⅓** | Panel from x 1120 (gradient 0→.82→.94); content x 1372–1868 | Takeaways, lists, a worked example |
| **Full-screen overlay** | Radial scrim rgba(3,5,10,.86→.95), title centered at top y≈46, content below y≈170, footer y≈986 | Concept explainers, comparisons, 3D |
| **Transition stinger** | 6 s, a skewed strip (-18°) of brand bands that fully covers the frame from ~0.8 s to 5.0 s, title on the cover | Section breaks ("What is an agent?") |
| **Pop-art callout** | Fully transparent, centered burst plus halftone, speed lines, stickers, sparks (`pop.js`, `window.POP`); hover animated on twos | Stats and punchlines ("128 to 1") |
| **3D** (three.js) | Usually full-screen: HTML scrim → WebGL canvas → HTML labels | Things that unfold in space: exploded layers, stacks, orbits, flows |

Never use ⅔-screen layouts; they were tried and retired. A ⅓ panel's content must stay inside its third. The rest of the frame stays empty so the speaker shows through.

## 4. Building a clip

- Copy `clips/_starter-2d.html` or `clips/_starter-3d.html` to `clips/NN-format-slug.html`. Keep `<base href="../">` as the first thing in `<head>`.
- **Timing is a pure function of t.**
  - Put all motion in `window.seek(t)`, using `P(t, start, dur, ease)` with `E.outC`, `E.outBack`, `E.inOutS`, `E.inOutC`.
  - Use `reveal(el, p, {dx, dy, s0, blur})` and `fadeOut(el, p)` for entrances and exits.
  - Don't use CSS animations, transitions, `requestAnimationFrame`, `Date` or `Math.random()`. For pseudo-randomness, use a seeded function of the index.
  - Set `window.__ready = true` after setup. Set `window.__dur` too.
- **Beats:** put the key times in a constant at the top, like `const B = {IN:.2, CARD:1.0, …}`. Map each one to a word in the script. Do entrances in about 0.4–0.6 s and stagger them 0.1–0.15 s. Fade out over the last ~0.5 s. End on a calm hold so the editor can extend it.
- **Colors come from tokens only.**
  - CSS: `var(--pink)`, `rgba(var(--pink-rgb),.4)`, `var(--cyan)`, `var(--gold)`, `var(--ink)`, `var(--mute)`, `var(--card-a)`.
  - JS, SVG and canvas: `TOK('--pink')` and `RGB.pink`.
  - 3D: `CSS.pink` and `BRAND.pink` from `stage3d.js`.
  - Never type hex values in a clip.
- **Fonts:** `'PPDisplay'` for headlines (use class `disp`), `'PPText'` for body text, `'KitMono'` for code and terminal text.
  - Run `fitText(el, maxW)` on every headline that sits in a fixed slot, after `document.fonts.ready`.
  - Box-drawing and terminal UI must use KitMono with exact-width rows, because CJK fonts render those characters double-width.
- **Components** in `shared.css`:
  - `.card` with a `.bar` (top accent), `.chip` / `.chip.pink` / `.chip.gold`
  - `.kicker`, `.disp`
  - `.avatar` for a human: `HUMAN_SVG`
  - `.agent` with `.ring` and `.halo` for a robot: `ROBOT_SVG`, with blinking via `eyesState(el, t, active)`
  - `.badge-check`
- **Icons:** `<span data-ic="Name"></span>` plus `hydrateIcons()`, or `iconImage('Name', color)` in 3D. Names are the Lucide names in `assets/icons.js` (`Object.keys(ICONS)`).
- **3D** (`stage3d.js`):
  - **Stage and camera:** `createStage()` gives a transparent renderer with 4× antialiasing. `st.aim(pos, target)` moves the camera. Call `st.render()` at the end of `seek`.
  - **Branded panels:** draw UI and text with Canvas2D in brand fonts using `canvasTexture()`. Map them onto `panelMesh()`, which is a rounded plane with UVs spanning the panel.
  - **Lines and glow:** `rrOutline()` and `fatLine()` give lines with pixel width. `glowSprite()` and `glowQuad()` are additive glows.
  - **Labels:** put crisp labels in HTML positioned with `project(camera, worldPoint)` rather than as 3D text.
  - **Draw order:** set `renderOrder` back to front explicitly for transparent layers.
  - **Speed:** about 0.4–1.5 s per frame in software.

## 5. Check stills before rendering the full clip

`python3 tools/preview.py clips/X.html out/stills 1.2,4,8,12 --sheet out/sheet.jpg`, then look at the sheet. To inspect a panel up close, pass `--crop "(1300,0,1920,1080)"` or open a single frame. Fix every page error it prints. Checklist:

- **Fit:** no text overflow, clipping or overlaps. Labels must not cover stat bars or buttons.
- **Glow:** glows aren't clipped into visible boxes. Use `clip-path: inset(-90px …)` instead of `overflow:hidden` on glowing containers.
- **Timing:** nothing appears before its beat. Easing with `E.outBack` overshoots, so compare progress against `> .01`, not `> 0`.
- **Format:** the empty part of the frame is truly transparent, and ⅓ content stays inside its third.
- **Mobile:** most viewers are on phones, so the smallest text should be about 15 px or larger at 1080p.
- **SVG gotchas:** glows on zero-height lines need `filterUnits="userSpaceOnUse"`, and gradient strokes need `gradientUnits="userSpaceOnUse"`.

## 6. Render, encode, verify, deliver

```bash
python3 tools/render.py clips/X.html out/fX --dur 12              # --jobs defaults to CPU count
CRF=14 tools/encwebm.sh out/fX out/NN-Format-Title.webm           # 14 panels/3D, 16–20 full-screen, 22 pop-art
tools/encprores.sh out/fX out/NN-Format-Title.mov                 # when the editor is Premiere or Final Cut
python3 tools/verify.py out/NN-Format-Title.webm out/vX --sheet out/vX.jpg
```

- **Verify every clip.** The first frame should be fully transparent (`alpha 0,0`), and the alpha should be correct mid-clip. Look at the verify sheet.
- **WebM decoding:** WebM must be decoded with `-c:v libvpx-vp9` or the alpha is silently dropped; `verify.py` handles this.
- **Which file to deliver:**
  - VP9 WebM with alpha is the default. It suits DaVinci Resolve, OBS and the web.
  - ProRes 4444 `.mov` suits Premiere and Final Cut. It's large, roughly 30 MB per second.
- **Delivering:** send the file. Name it `NN-Format-Title-Case.webm`. Give one line saying what it shows and the starting words for placement, plus a short beat table (time → what appears → the word it lands on) when the clip has several beats.
- **Packaging:** offer to re-zip the kit with new clips in `clips/`. The user then keeps the latest version and attaches it next time.