---
name: dejunk-ui
description: Grade an interface for junk, meaning copy, numbers, buttons and other elements that add load without adding value. Catches small text around the content, metrics the screen already shows, and loose buttons that belong in a filter, dropdown or ellipsis menu, and judges the cognitive load of the whole view. Use when reviewing, decluttering or simplifying a screen, page or dashboard.
---

# Dejunk UI rubric

Grades a screen by what should not be on it. Junk is anything that makes the person spend attention and gives nothing back: a line of text nobody needed, a number the screen already shows, a button used once a month that sits at rest beside the one used every day. Every element draws on the same small budget of attention, so the question for each is what it costs the person and what it pays back. For built work, grade what renders, not what the source says.

Before grading, write down the person and the one task this view serves. Junk depends on the task: a count that is noise on a dashboard may be the whole point of a billing page.

This rubric grades what to remove, and whether removing it left the view easy to take in. It does not grade whether the result is attractive or accessible, so use the [design](./design.md) rubric for that, or the [writing](./writing.md) rubric for the words that stay. The [show-dont-tell](../skills/art-design/show-dont-tell/SKILL.md) skill does the cutting of copy that this rubric grades.

## Gates

- **A cut removed something the person needs to finish the task or to avoid harm**, such as an error message, the warning before a destructive action, or the only route to a function: cap at D.

## Criteria

### 1. Copy earns its place (core)

Does each piece of text, especially the small text around the content, tell the person something the screen could not show any other way?

Evidence: list every piece of text in reading order, and look hardest at what sits around the content: subtitles, captions, helper lines, eyebrows, footers, descriptions on cards, and empty-state paragraphs. Cover each one and ask whether the person would act differently, or get stuck, without it. Mark each cut, show or keep, and note the share you would cut.

- **S** Every piece of text carries something the screen cannot show another way, and the screen reads whole with no gap where text might have been. Help appears where the need arises, at the error or at the first use, and not before. No one who looks can find a word to cut.
- **A** Almost all text is needed: labels, values, errors, and words for risky actions. One or two lines could go, and none repeats the heading or the control beside it. Small text is rare, and each piece earns its place.
- **B** Mostly lean. A few lines restate what is next to them, such as a subtitle echoing its heading or a hint under a self-explanatory field, but they are not everywhere and cutting them is painless.
- **C** A pattern of filler: a subtitle under every heading, a helper line under every field, card descriptions that repeat the card title. The reader learns to skip the small text, and the screen still works.
- **D** Text crowds the content: instruction paragraphs, explanations of controls that look like what they do, and promotional lines in the margins. The person has to sift to find the content.
- **F** Words bury or replace the content. The screen is mostly text about the screen, and the task is hard to find.

### 2. Numbers earn their place

Is every number, count, percentage and trend one the person acts on, and shown once?

Evidence: list every figure, badge, trend arrow and stat tile. For each, ask what the person would decide or do differently with it. Then look for the same fact elsewhere on the screen: a count beside the list it counts, a total above a chart that plots it, a percentage next to its own progress bar. Check that each figure that stays carries its unit, period or comparison.

- **S** Each figure answers a question the person is asking in this place, or is shown by the screen's own shape, such as the length of a bar or the rows of a table, rather than typed out again. The few numbers present are the ones acted on, and each carries its own context.
- **A** Every number changes what the person does or knows, and none restates another element on the screen. Units, periods and comparisons are clear. At most one figure is borderline.
- **B** Mostly needed. One or two figures duplicate something visible nearby or lack context, and removing them costs nothing.
- **C** A strip of stats or badges nobody acts on, or one fact shown two or three times, such as a count in the tab, the header and the chart title. The reader must work out which number matters.
- **D** Numbers are decoration: vanity metrics, counts of things that are plainly visible, precision no decision needs, or figures with no unit or period so they cannot be read. They compete with the primary content.
- **F** Numbers mislead: they contradict each other, stand in for data that is not there, or imply a precision the data does not have.

### 3. Controls earn their place (core)

Is one primary control visible at rest, with everything else placed where a person looks for it: narrowing in a filter, choosing among options in a dropdown, and per-item or rare actions in an ellipsis menu?

Evidence: list every button, icon button, toggle, chip and button-styled link visible at rest. Label each as the primary action, a frequent secondary, a filter or view option, a rare or bulk action, or a duplicate of another route to the same thing. Note which are loose on the screen and which sit in a filter, dropdown or ellipsis menu. Tab through and count the stops before the content.

- **S** Each view has one obvious primary control. The rest are placed by kind: narrowing in a filter, choosing among options in a dropdown, rare and per-item actions in an ellipsis menu. Only what is used every visit stays loose, and the menus are short and ordered by use, so tucking things away has not made a junk drawer. Nothing has two routes.
- **A** One clear primary and at most a couple of frequent secondary controls in the open. Everything else sits in a filter, dropdown or ellipsis menu, where a person would look. The worst fault is a single duplicate or a single button that belongs in a menu.
- **B** Mostly well placed. A few loose buttons that belong in a menu, such as export or archive beside every row, or one action with two routes.
- **C** Loose secondary buttons compete with the primary: several same-weight buttons in a row, the same set of actions repeated on every card or row, or links styled as buttons. The person hunts for the main one.
- **D** A wall of buttons. Rare, bulk and admin actions sit at rest at the same weight as the primary, or several routes lead to one action. The primary action is no easier to find than the rest.
- **F** The person cannot tell which control does the main thing, because there are too many to scan or the one needed is hidden where nobody would look.

### 4. Cognitive load of the whole view (core)

Does the view as a whole ask the person to hold and choose among only a few things at a time?

Evidence: blur the screenshot or squint, and count the separate things competing for attention. Count the choices offered before the first action. Run a five-second test: ask what the person remembers and what they would do first. Then remove the lowest-value quarter of elements in your head and see whether anything important goes with them. Check that related things are grouped and unrelated things are apart.

- **S** The view feels calm though the task is not simple. Attention goes to one thing first and then in the order the design chose, and the person never holds more than a few things in mind. Detail arrives on demand and at the moment of need. Removing any element would cost something.
- **A** One clear focal point, a handful of choices, related things grouped, and detail revealed on demand. The five-second test gets the right answer.
- **B** Mostly calm. One region is busier than it needs to be, or one set of choices is longer than it should be, but the hierarchy holds.
- **C** Everything has the same weight, or several things shout at once, so the person scans and compares to find what matters. Detail is shown up front instead of on demand.
- **D** The person is overloaded: no clear place to start, dense rows of small data, many similar controls and figures, and the need to remember one part of the screen while reading another.
- **F** So much competes that the task is not visible, and a new person would not know where to begin.

### 5. What was cut stays findable

Does taking things away leave the person able to find what they still need, at the moment they need it?

Evidence: for each thing removed or hidden, ask where a person who needs it would look and how many steps it takes. Check the risky cases: errors, warnings before destructive actions, units, permission reasons, and guidance for a first-time user. Check hidden things by keyboard and on touch, and check that every icon-only control has a name. Ask whether anything now in a menu is used every visit.

- **S** Whatever was removed is either truly not needed or one step away at the moment of need, such as a menu item, an error at the field, or a detail opened by a control that works on keyboard and touch. Words remain exactly where the stakes are, and rare things sit where that kind of thing lives.
- **A** Nothing needed is missing. Rare actions and detail are one step from where a person would look, by keyboard and touch too, and risky actions and errors still speak in words.
- **B** Nothing essential is lost. One rare item takes a moment to find, or one icon-only control lacks a name.
- **C** Some cuts left a gap: an icon that cannot be decoded without hovering, a useful detail moved into a tooltip that touch cannot open, or a menu holding actions people use every visit.
- **D** Over-pruned: a needed unit, explanation or warning is gone, a frequent action is behind an ellipsis, or content is reachable only by hover.
- **F** The cuts remove a way to finish the task or to stop a harm, such as an error that says nothing, a destructive action with no confirmation, or the only route to a function gone.

## Climbing

- **C to B:** do the junk tally. Cover each piece of text, each number and each button in turn, and remove what nobody would miss. Choose the one primary action per view, and move every secondary that is not used each visit into a filter, dropdown or ellipsis menu.
- **B to A:** hunt for duplicates: the same fact, count, label or action in two places. Keep the one beside where it is used. Replace a typed figure with the thing itself, such as a bar, a dot or a row count the table already shows. Then check what you hid: tab through it, try it on touch, and make sure rare things are one step away and errors still speak.
- **A to S:** ask what the view would look like with half its elements, and remove until someone would miss something, then put back only that. Look for one element that can do the job of two. Move each remaining explanation to the moment it is needed, such as inline at the error or at the first use.
