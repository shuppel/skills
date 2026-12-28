---
name: design
description: Grade visual and interface design, such as a UI, page, screen, slide, poster or graphic, on task fit, hierarchy, usability, accessibility, visual craft and character. Use when reviewing or improving a design or a built interface.
---

# Design rubric

Grades a design as something a specific person looks at and, usually, uses. Covers interfaces, pages, slides, posters and graphics, whether mocked up or built. For built work, grade what renders, not what the source says. It does not grade the business case (use the prd rubric) or the words in an interface (use the ui-copy rubric).

## Gates

- **The primary task cannot be completed, or the primary content cannot be read**: cap at D.
- **Fails basic legibility** (text below readable contrast or size, or layout broken at a target size): cap at C.

## Criteria

### 1. Task and audience fit (core)

Does the design help this person do or understand this thing?

Evidence: write down the person, the one task and what success looks like. Walk through the task on the design from the start screen to the finish, counting the steps and the points where you hesitate.

- **S** The design makes the task feel obvious and a little delightful. It anticipates what the person needs next, and removing any element would make the task harder.
- **A** The task is clear and quick on first contact. Content and controls match what the person came to do, with no work for the user that the design could have done.
- **B** Serves the task. A step or two is more effortful than needed, or one audience need is overlooked.
- **C** The task can be done but the person has to figure out how: unclear labels, a detour, or controls that do not match their mental model.
- **D** The design serves the designer's idea of the product more than the person's task. Most users would stumble.
- **F** The person cannot do or understand what the design is for.

### 2. Hierarchy and cognitive load (core)

Does the design guide attention, and keep the number of decisions small?

Evidence: squint, or blur the screenshot, and note what stands out. Count the choices and competing focal points on each view. Run a five-second test: what would someone remember?

- **S** Attention moves in exactly the intended order, and the view feels calm even when the content is dense. Complexity is revealed when needed and hidden when not.
- **A** One clear focal point per view, a clear order after it, a manageable number of choices, and related things grouped and unrelated things separated.
- **B** The hierarchy mostly works. One element competes for attention, or one view offers more choices than it needs to.
- **C** Several things shout at once, or everything is the same weight. The user has to scan and compare.
- **D** No evident order. The user is overloaded or does not know where to begin.
- **F** The structure obscures the content or the actions.

### 3. Usability and interaction

Do controls behave as expected, and does the design handle every state?

Evidence: use it. Click, tap, tab and type, including wrong input. Visit empty, loading, error, success and long-content states. Check target sizes on a touch screen.

- **S** Interaction feels inevitable: controls are where the hand expects them, feedback is immediate and proportionate, errors prevent themselves, and every state has been designed.
- **A** Controls are easy to find and hit, feedback is clear, and empty, loading, error and edge states are designed.
- **B** Works as expected on the main flows. Some states, such as errors or empty views, are plain or missing.
- **C** Usable on the happy path. Small or crowded targets, unclear feedback, or states that dead-end.
- **D** Interactions surprise the user, and errors leave them stuck or unsure what happened.
- **F** Controls do not work, or do not look like controls.

### 4. Accessibility and inclusion

Can people with different abilities, devices and conditions use it?

Evidence: check contrast, tab through with a keyboard, zoom text to 200 percent, view in grayscale, and check at a small viewport. Check that nothing relies on color, hover or motion alone.

- **S** Accessibility shapes the design rather than patching it. It works by keyboard and screen reader, adapts to text size, motion and color preferences, and the accessible path is as good as the default one.
- **A** Meets contrast and size standards, is fully keyboard operable with visible focus, does not rely on color alone, and works at different sizes.
- **B** Mostly accessible. A few contrast, focus-order or label gaps that are easy to fix.
- **C** Passable for a typical user in good conditions, but fails on keyboard, zoom or color-blindness checks.
- **D** Inaccessible in significant ways, such as low contrast or mouse-only operation.
- **F** Excludes whole groups of users from the primary task.

### 5. Visual craft

Are layout, type, color and spacing consistent and deliberate?

Evidence: check alignment and spacing against a grid or a scale, count the type sizes and colors in use, and look for near-misses (almost aligned, almost the same color). Compare each component with its siblings.

- **S** Every detail is intentional, and the system is visible in how the parts relate. Rhythm, proportion and restraint make it look effortless, and it holds at every size.
- **A** Consistent type scale, spacing and palette, with tight alignment and no stray styles. Looks professionally finished.
- **B** A coherent system with a few inconsistencies: a one-off spacing, a stray size, an uneven alignment.
- **C** Tidy enough but unsystematic. Many sizes, spacings or colors, and some alignment drift.
- **D** Inconsistent and cluttered. Reads as assembled rather than designed.
- **F** Chaotic or broken: overlapping elements, clipped content, unreadable type.

### 6. Character and originality

Does it have a point of view that fits its subject, rather than a generic template look?

Evidence: cover the logo and ask whether you would know whose design it is. List what is distinctive and whether each distinctive choice serves the subject or is only decoration.

- **S** A distinct, cohesive identity that feels specific to the subject and audience, with at least one idea others would borrow. Nothing is there only for show.
- **A** Clear personality that fits the subject. Distinctive choices serve the content, and it would not be mistaken for a template.
- **B** Some character, such as a considered palette or type pairing, around a conventional layout.
- **C** Competent but generic, with defaults and stock patterns and little sign of a decision.
- **D** Distinctive in ways that fight the content, or a patchwork of unrelated styles.
- **F** No identity, or an identity that harms the message.

## Climbing

- **C to B:** decide the one thing each view is for and make it the biggest and most prominent. Fix everything that fails contrast, size or alignment. Design the empty and error states.
- **B to A:** reduce the choices on each view. Snap spacing and type to a scale. Tab through it, zoom it, view it in grayscale and on a phone, and fix what breaks. Remove every style that appears once.
- **A to S:** ask what the design would look like if it had one more rule and one fewer element. Find the idea that makes it specific to this subject, and let it organize the details. Remove what is only decoration.
