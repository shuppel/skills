# Review mode

Look at a design, find where it costs people effort, and say how to fix it, naming the law that explains each cost. By default this mode only suggests. It edits nothing unless the person asks (see step 7).

## 1. Establish context

Before you judge, know three things: who uses this, what task they came to do on this screen, and what kind of surface it is (use the list in `surfaces.md`). Add the device if it matters. Infer them from the design when you can. If the task is truly unclear, ask once, in one message.

Do not review in the abstract. The same screen can be right for experts and wrong for first-time users. State your assumptions on the first line of the report so the person can correct them.

## 2. Look, and measure

Get the design in front of you:

- **Screenshot or image**: view it.
- **URL or local HTML**: open it in a browser tool if you have one (Playwright, a Chrome extension, DevTools). View it at about 1280 px and about 390 px wide, then run `scripts/measure.js` on each.
- **Component code**: read it. If it can be rendered, render it and measure.
- **Design file** (Figma and similar): use the design connector if one is available. Otherwise ask for a screenshot.
- **A description only**: say that you reviewed a description, not a design, and keep every finding conditional.

`scripts/measure.js` is one expression that returns a plain object. Evaluate its contents in the page: in Playwright, `page.evaluate(fs.readFileSync(path, 'utf8'))`; in a Chrome extension, its JavaScript tool; in DevTools, paste it into the console. It reports:

| Key | What it shows | Laws |
|---|---|---|
| `targets` | Tap and click targets under 24 px and under 44 px, and ones with under 8 px between them | Fitts |
| `choiceGroups` | Groups of peer options with 7 or more items, such as menus, tab rows and button rows | Hick, Miller |
| `firstView` | Counts of targets, filled buttons and words visible without scrolling | Cognitive Load, Occam, Von Restorff |
| `vocabulary` | How many font sizes, font families and text colors are in use, and the share each one carries | Occam, Similarity, Prägnanz |
| `forms` | Fields per form, grouping, fields with a placeholder and no label | Miller, Working Memory |
| `labelSpacing` | Labels sitting closer to the field above than to their own | Proximity |
| `text` | Lines that run past about 90 characters, and text under 12 px | Cognitive Load |

Its numbers are leads, not verdicts. It cannot see intent: a nav with nine items may be correct, and a 20 px icon inside a 44 px button is fine. Check each lead against the design before you cite it. It does not measure contrast, keyboard use or screen readers, and it cannot measure response time. Put those under **Not checked**.

## 3. Scan

Start with the three to five laws `surfaces.md` lists for this surface. Then go down the index in `laws.md` and ask of each "does this design show this signal?" Take forward only the ones with real evidence. If you cannot say what the person loses, drop it.

## 4. Write findings

Each finding has exactly these parts:

- **Observation**: what you saw, where, with a number or a quote when you have one ("the Save button is 28 by 28 px", "the top navigation has 11 items").
- **Law**: the law or laws at stake. Name the one that explains the cost best; add a second only if it adds something.
- **Cost**: who is slowed, confused or lost, doing what. "Users scanning for pricing will not find it" is a cost. "Violates Hick's Law" is not.
- **Fix**: the smallest concrete change that removes the cost. A specific move or value ("grow the hit area to 44 by 44 with padding", "keep Save as the only filled button and make Cancel a text button"), not "make it bigger" or "simplify".
- **Severity**: how bad it is.
  - **Blocker**: people cannot complete the task.
  - **Major**: most people are slowed or misled.
  - **Minor**: some people meet friction.
  - **Polish**: a nice improvement, nothing is lost without it.
- **Tension** (only when it applies): the other law the fix trades against, and why you chose as you did. See the end of `laws.md`.

Check every finding before you keep it:

- Is the cost real for this person doing this task, or only true in general?
- Does the fix change anything else on the screen?
- Is it a matter of taste? If so, drop it.

## 5. Prioritize

Order findings by severity, then by how cheap the fix is. Lead with at most five under **Fix first**. Put the rest in a short list. Also write down two or three things the design already does well and the law behind each, under **Keep**, so a rewrite does not undo them.

## 6. Report

Use this shape. Keep each finding to what is needed, and do not paste the measurement output.

```markdown
## UX review: <what was reviewed>

**Context assumed**: <who, task, surface, device>
**Verdict**: <one or two sentences naming the main way this design costs people effort>

### Fix first
1. **<Short title>** (<Severity>). Law: <law>
   - Observation: <what, where, number>
   - Cost: <who loses what>
   - Fix: <the smallest concrete change>
   - Tension: <only if it applies>

### Also worth fixing
- <Title> (<Severity>, <law>): <fix in one line>

### Keep
- <What works, and the law it honors>

### Not checked
<What you could not assess: response time, contrast, keyboard use, real users>

Rubric: <name and tier>   (only when a rubric is in play; see the rubric hook in SKILL.md)
```

Then stop. Do not offer a rewrite of the whole design.

## 7. Applying fixes

Do this only when the person asks. Work through the findings in order of severity. Make each change small, keep the codebase's own components and tokens, and never add a second styling system. After the fixes, re-measure if you can, and confirm that no **Keep** item was lost. Report what changed against each finding, and what you left alone and why.
