# The laws

Thirty laws, principles and effects that recur in interface design, grouped by what they govern. The set follows the one popularized by Jon Yablonski's *Laws of UX*; the wording here is this skill's own.

Each entry has the same four parts:

- **Claim**: what the law says.
- **Check**: what a violation looks like in a real design.
- **Fix**: the smallest move that removes the cost.
- **Mind**: where the law stops applying, or how it is usually misused. Read this before you cite the law.

## Index

| Law | The question it asks |
|---|---|
| **Simplicity and decision effort** | |
| [Occam's Razor](#occams-razor) | What task fails if I remove this? |
| [Hick's Law](#hicks-law) | How many peer options is the person choosing between? |
| [Choice Overload](#choice-overload) | Are there many similar options with no way to narrow them? |
| [Pareto Principle](#pareto-principle) | Does the main task get the most weight? |
| [Tesler's Law](#teslers-law) | Who is carrying the complexity, the system or the user? |
| **Mental effort and memory** | |
| [Cognitive Load](#cognitive-load) | How much effort goes on the interface instead of the task? |
| [Working Memory](#working-memory) | Must the person remember something from another screen? |
| [Miller's Law](#millers-law) | Is a long run of items or characters left ungrouped? |
| [Chunking](#chunking) | Is related information grouped into meaningful units? |
| [Serial Position Effect](#serial-position-effect) | Is something important buried in the middle of a list? |
| **Familiarity and expectation** | |
| [Jakob's Law](#jakobs-law) | Does this work like the other products people use? |
| [Mental Model](#mental-model) | Does it match how the person thinks the system works? |
| [Postel's Law](#postels-law) | Does it accept messy input and give back clean output? |
| [Paradox of the Active User](#paradox-of-the-active-user) | Is help in context, or in a manual nobody reads? |
| **Perception and grouping** | |
| [Law of Proximity](#law-of-proximity) | Are related things closer than unrelated things? |
| [Law of Similarity](#law-of-similarity) | Does one look mean one role? |
| [Law of Common Region](#law-of-common-region) | Is a group marked by a shared container where it needs to be? |
| [Law of Uniform Connectedness](#law-of-uniform-connectedness) | Are sequential or related items visibly linked? |
| [Law of Prägnanz](#law-of-prägnanz) | Is the simplest reading of this layout the intended one? |
| **Attention and emphasis** | |
| [Von Restorff Effect](#von-restorff-effect) | Is the one thing that matters the thing that stands out? |
| [Selective Attention](#selective-attention) | Will someone doing their task actually see this? |
| [Aesthetic-Usability Effect](#aesthetic-usability-effect) | Is good looks hiding a usability problem? |
| **Motor control and timing** | |
| [Fitts's Law](#fittss-law) | Can the target be hit quickly and accurately? |
| [Doherty Threshold](#doherty-threshold) | Does the system respond fast enough to feel instant? |
| [Parkinson's Law](#parkinsons-law) | Does the interface let the task take longer than it must? |
| **Motivation and emotion** | |
| [Flow](#flow) | Does challenge match skill, with feedback, and no interruptions? |
| [Goal-Gradient Effect](#goal-gradient-effect) | Does the person know how far they are from done? |
| [Zeigarnik Effect](#zeigarnik-effect) | Can unfinished work be resumed and seen? |
| [Peak-End Rule](#peak-end-rule) | How does the best, worst and last moment feel? |
| [Cognitive Bias](#cognitive-bias) | Do defaults and framing serve the person or only the business? |

The catalogue ends with [the common tensions](#tensions-between-laws).

---

## Simplicity and decision effort

### Occam's Razor

- **Claim**: Among designs that do the job equally well, the simplest is best. Do not add elements, steps or options beyond what the job needs.
- **Check**: Elements that serve no task. Two paths to the same action. Decorative chrome. Steps that exist for the team rather than the person. Settings nobody asked for.
- **Fix**: Delete it, merge it, or give it a default. Ask of each element "what task fails without this?" and remove the ones where the answer is none.
- **Mind**: Simplest that works, not simplest possible. Removing a label people rely on, or a familiar pattern (Jakob), is not simplification. Simplifying the surface can also push complexity somewhere else (Tesler).

### Hick's Law

- **Claim**: Decision time grows with the number and complexity of the choices, roughly with the logarithm of the number of options.
- **Check**: Menus, toolbars, pricing tiers, settings pages or button rows with many peer options. Several equally weighted calls to action in one view.
- **Fix**: Cut, group and rank. One primary action. Reveal advanced options on request. Order by how often each is used. Split a big decision into short steps.
- **Mind**: The effect is strongest for unfamiliar, equally likely options. A well-sorted familiar list (an alphabetical country picker) and an expert scanning familiar controls barely suffer. Hiding too much costs discoverability and extra clicks, so group before you hide.

### Choice Overload

- **Claim**: Too many options, especially similar ones that are hard to compare, can delay or prevent a decision and lower satisfaction with it.
- **Check**: A product grid or plan table with many near-identical options and no filter. A first-run step that says "choose from 40 templates".
- **Fix**: Offer filters and sorting. Recommend a default ("most popular", "best for teams"). Compare side by side. Curate a short list with "see all" behind it.
- **Mind**: The evidence is mixed. Large sets work when people know what they want. Treat it as a risk for open-ended choices among unfamiliar, similar options, not a reason to shrink every list.

### Pareto Principle

- **Claim**: Roughly 80% of use comes from 20% of the features or paths.
- **Check**: A screen that gives rarely used functions the same weight as the main task. Navigation organized by org chart instead of by what people do.
- **Fix**: Find the vital few tasks (from analytics, support tickets or the brief). Make them fast and prominent. Move the rest down a level rather than out.
- **Mind**: 80/20 is a pattern, not a measurement. Use real usage data when you can get it. The long tail still has to be findable, and accessibility and error recovery are not part of "the other 80%".

### Tesler's Law

- **Claim**: Every system has complexity that cannot be removed, only moved. The question is who deals with it, the system or the user.
- **Check**: A "simple" screen that asks the person for something the system could infer. Fields for data you already hold. Settings that expose how it is built.
- **Fix**: Move the complexity into the system: sensible defaults, autodetection, remembered choices, input in many formats. Leave it with the user only where it gives them control they want.
- **Mind**: Moving complexity into the system costs engineering and can make behavior opaque. Keep an escape hatch for the cases the system gets wrong.

---

## Mental effort and memory

### Cognitive Load

- **Claim**: People have limited mental resources, and effort spent on the interface is effort not spent on the task. Split the load into three kinds: **intrinsic** (the task itself), **extraneous** (caused by the interface, which you can cut) and **germane** (effort that builds understanding, which you keep).
- **Check**: Competing visual elements. Jargon. Making people remember something across steps. Unclear hierarchy. Interruptions. Several things animating at once.
- **Fix**: Cut extraneous load. Show a clear hierarchy, use plain words, present one thing at a time, let people recognize instead of recall, and keep patterns consistent.
- **Mind**: Some tasks are heavy by nature, such as a tax return. The goal is to spend the person's effort only on that, not to make every screen light.

### Working Memory

- **Claim**: People hold only a few items for a short time, and lose them when interrupted.
- **Check**: Instructions on one screen that are needed on the next. A code or value to retype from an earlier step. Comparing items across pages. Labels that vanish once you type (placeholder-only fields).
- **Fix**: Keep needed information visible where it is needed. Carry values forward. Allow side-by-side comparison. Keep labels persistent. Save state across interruptions.
- **Mind**: Capacity is small (about four chunks is the current estimate, not seven) and shrinks under stress and distraction.

### Miller's Law

- **Claim**: The average person can hold about seven (plus or minus two) items in short-term memory.
- **Check**: A long ungrouped list. A phone, account or card number shown as one unbroken run of digits. A form with a dozen undifferentiated fields.
- **Fix**: Chunk. Group into labelled sections, break long strings into groups (4-4-4-4), and use progressive disclosure.
- **Mind**: This is about memory, not a cap on menu length or scanning. Newer estimates put capacity near four chunks. Never justify an arbitrary limit with "because Miller".

### Chunking

- **Claim**: Grouping information into meaningful units makes it easier to process and remember.
- **Check**: Walls of text. Unbroken lists. A long form with no sections. Numbers with no grouping.
- **Fix**: Add headings, short paragraphs, labelled groups and whitespace. Format numbers in groups.
- **Mind**: The chunks must be meaningful to the person's task. Arbitrary groups of five are just noise.

### Serial Position Effect

- **Claim**: People remember the first and last items in a series best, and the middle worst.
- **Check**: The most important navigation item, plan or step sitting in the middle of a list.
- **Fix**: Put the most important items first and last, and the least critical in the middle. A primary action often belongs at the end.
- **Mind**: This is about memory, not importance. Do not shuffle a list whose order carries meaning (chronological, alphabetical, ranked).

---

## Familiarity and expectation

### Jakob's Law

- **Claim**: People spend most of their time on other products, and expect yours to work the way those do.
- **Check**: Reinvented standard controls. Unusual placement of logo, navigation, search, cart or account. Custom scrolling. Icon-only buttons with idiosyncratic icons.
- **Fix**: Follow platform and category conventions for common jobs. Innovate where it creates real value, not on the basics.
- **Mind**: Convention is not sacred, and a bad convention still needs fixing. A new pattern can be worth its learning cost when the payoff is large. When you break one, teach it at the moment of use.

### Mental Model

- **Claim**: People bring an internal model of how a system works, and a design succeeds when its behavior matches that model.
- **Check**: Words from the organization instead of the user. Actions with consequences people would not predict ("Archive" that deletes). Structure that mirrors internal systems.
- **Fix**: Use the user's words (from research, support tickets, search queries). Use familiar metaphors with care. Show system state so the model stays correct.
- **Mind**: Models differ between user groups. Check with real people (interviews, card sorting) rather than assuming yours matches theirs.

### Postel's Law

- **Claim**: Be liberal in what you accept, conservative in what you produce.
- **Check**: A field that rejects valid input for format reasons (spaces in a card number, a "+1" in a phone number, trailing space in an email). Search with no typo tolerance. Error messages that blame the person.
- **Fix**: Normalize input in code. Accept several formats, tolerate typos and case, and show what you understood. Produce clean, consistent output.
- **Mind**: Be liberal about format, not meaning. An ambiguous input (03/04) must be resolved by asking, not guessing. Security validation still applies.

### Paradox of the Active User

- **Claim**: People do not read manuals. They start using the product at once, and stay with the features they already know.
- **Check**: Onboarding as a long tutorial. Help that lives in a separate document. Features that need instructions to find.
- **Fix**: Teach in context with empty states, inline hints and tooltips at the point of use. Make the first step obvious and immediately useful.
- **Mind**: This is not "no help". People do use targeted help at the moment they need it.

---

## Perception and grouping

These are the Gestalt principles. When cues conflict, an explicit link (uniform connectedness) or a container (common region) generally wins over proximity and similarity, so check what the person will actually see as grouped.

### Law of Proximity

- **Claim**: Things that are near each other are seen as related.
- **Check**: A label closer to the previous field than to its own. Equal spacing between everything, so there are no groups. A button floating away from the content it acts on.
- **Fix**: Make the gap inside a group clearly smaller than the gap between groups. Put an action next to what it affects.
- **Mind**: A container or a connecting line can override proximity, so check what the person will actually see as grouped.

### Law of Similarity

- **Claim**: Elements that look alike are seen as the same kind of thing with the same function.
- **Check**: Clickable things styled like plain text, or plain text styled like links. Two button styles for one role. Decorative elements that look interactive.
- **Fix**: One style per role, applied everywhere. Make interactive things look interactive, and nothing else.
- **Mind**: Overdoing it flattens everything. Differentiate roles on purpose (primary against secondary).

### Law of Common Region

- **Claim**: Elements inside a shared bounded area are seen as a group.
- **Check**: Related fields with no container. Unrelated items inside the same card. Borders on everything.
- **Fix**: Use a card, panel or tinted background to group. Remove borders where spacing already groups.
- **Mind**: Boxes add visual noise, which is extraneous load. Try spacing first. Boxes nested around everything stop meaning anything.

### Law of Uniform Connectedness

- **Claim**: Elements visually connected by lines, color or a frame are seen as more related than elements that are not.
- **Check**: Steps in a process with nothing linking them. A stepper with no rail. Wide table rows that are hard to follow across.
- **Fix**: Connect with lines, a shared color band or a rail. Add row rules or zebra striping to wide rows.
- **Mind**: It is the strongest grouping cue, so use it for sequence and hierarchy, not decoration.

### Law of Prägnanz

- **Claim**: People read ambiguous or complex visuals as the simplest form they can.
- **Check**: A layout that is almost aligned but not quite, so no grid is visible. Complex icons or charts that can be misread. Overlapping shapes with no clear figure.
- **Fix**: Align to a visible grid. Use simple geometry. Make the intended reading the simplest one.
- **Mind**: The simplest reading may not be the one you meant. Test icons and charts with someone who did not make them.

---

## Attention and emphasis

### Von Restorff Effect

- **Claim**: When several similar items are present, the one that differs is the one noticed and remembered.
- **Check**: Several things highlighted, so every button is loud. The one thing that matters (the price, the primary action, the error) not distinguished.
- **Fix**: Reserve the strongest emphasis for the single thing per view that matters most. Make that one differ in more than color if it has to be seen.
- **Mind**: Emphasis is relative, and every extra highlight dilutes the rest. Never rely on color alone.

### Selective Attention

- **Claim**: People focus on what is relevant to their goal and filter out the rest, including content that looks like advertising.
- **Check**: Important information styled like a banner or ad. A key message shown away from where eyes are during the task. Notifications competing with the task.
- **Fix**: Put critical information inside the task flow, styled like content. Avoid ad-like styling for real content. Remove competing motion.
- **Mind**: Attention follows the task. Task-relevant content gets seen almost anywhere, and irrelevant content gets missed anywhere. Learn the task first.

### Aesthetic-Usability Effect

- **Claim**: People see attractive interfaces as more usable and forgive minor problems in them.
- **Check**: When you review a design and it looks good, be more suspicious, not less. Polished mockups can hide real friction.
- **Fix**: Spend visual polish on clarity: hierarchy, spacing, alignment. Judge usability by whether people complete tasks, not by how the design looks.
- **Mind**: The effect can mask problems in usability testing, and it does not rescue a design that blocks the task.

---

## Motor control and timing

### Fitts's Law

- **Claim**: The time to hit a target grows with its distance and shrinks with its size.
- **Check**: Small or tightly packed tap targets. A primary action far from where the pointer or thumb already is. A destructive action next to a constructive one. Tiny close buttons and checkboxes.
- **Fix**: Make touch targets at least 44 by 44 CSS px (the WCAG 2.2 AA floor is 24 by 24). Pad the target rather than only enlarging the glyph. Leave at least 8 px between adjacent targets. Put the primary action near the last interaction. Separate destructive actions from primary ones. On desktop, screen edges and corners are easy targets; on touch they are not.
- **Mind**: Bigger is not always better. A huge primary target competes with everything else (Von Restorff, Occam). Dense expert tools may keep rare targets small, but not below the AA floor.

### Doherty Threshold

- **Claim**: People stay productive when the system responds in under about 400 ms. Slower feels like waiting.
- **Check**: No visible acknowledgment of an action within about 100 ms. A spinner where a skeleton could go. A blocking operation. A long operation with no progress.
- **Fix**: Acknowledge input at once with a pressed state or optimistic update. Show progress for anything over about a second. Use skeleton screens. Prefetch what is likely next. Keep transitions short, roughly 100 to 300 ms, since a long animation on a repeated action becomes the delay.
- **Mind**: Perceived speed matters as much as measured speed, but do not fake it. A progress bar that lies is manipulation. This is something a static review cannot measure; say so.

### Parkinson's Law

- **Claim**: Work expands to fill the time available. In an interface, a task takes as long as the interface lets it.
- **Check**: Forms that ask for everything up front. No way to speed up a repeated task. Needlessly long timeouts.
- **Fix**: Shorten the path with autofill, defaults, remembered values, saved details and one-tap flows. Remove steps.
- **Mind**: Do not impose artificial time pressure such as a countdown timer. That is manipulation unless the deadline is real.

---

## Motivation and emotion

### Flow

- **Claim**: People are most engaged when challenge matches skill, with clear goals and immediate feedback.
- **Check**: Difficulty that jumps. No feedback during an action. Interruptions (modals, notifications) in the middle of a task.
- **Fix**: Ramp difficulty gradually. Give instant feedback. Keep interruptions out of the middle of a task.
- **Mind**: This applies most to games, creative tools and learning. In a transactional interface, "flow" mostly means "do not get in the way".

### Goal-Gradient Effect

- **Claim**: People work harder as they get closer to a goal, and visible progress is motivating.
- **Check**: A multi-step flow with no sense of position or remaining effort.
- **Fix**: Show progress honestly ("step 2 of 4"). Where it is true, start with something already done. Make the last steps the shortest.
- **Mind**: Progress must be real. Inflated or fake progress is manipulation. A long visible step count can also discourage people, so shorten the flow first.

### Zeigarnik Effect

- **Claim**: Unfinished tasks stay in mind more than finished ones.
- **Check**: Drafts, carts or multi-step processes that lose their state. No way to see what is incomplete.
- **Fix**: Save progress automatically. Let people resume where they stopped and show what is pending. Mark completion clearly so it feels finished.
- **Mind**: The original memory effect has not replicated consistently, so treat this as a heuristic for resumption, not a proven fact about memory. Do not nag people with pending tasks to pressure them.

### Peak-End Rule

- **Claim**: People judge an experience mainly by its most intense moment and its ending, not by the average.
- **Check**: A flow that ends on an error, an upsell or a dead end. A confirmation screen that is a blank "Success". The worst moment (a failure, a wait) left unacknowledged.
- **Fix**: Make the ending clear, with a confirmation and a next step. Spend design effort at the moments of highest emotion (error, success, waiting), and fix the worst moment first.
- **Mind**: This does not excuse a poor middle. It is a guide to where polish buys the most.

### Cognitive Bias

- **Claim**: People's judgments are systematically shaped by shortcuts such as anchoring, the default effect, social proof and loss aversion.
- **Check**: Defaults that favor the business over the person. A price anchored against a fake "was" price. Framing that makes one option sound like the only reasonable one.
- **Fix**: Choose defaults that most people would choose for themselves. Present information honestly. Check how framing shifts choices.
- **Mind**: Biases are leverage, which is why manipulation lives here. Use them only to help someone make the decision they would make with full information.

---

## Tensions between laws

Laws disagree. When a fix trades one for another, decide on purpose and say so.

| Tension | How to settle it |
|---|---|
| **Occam against Jakob**: removing an element against a familiar pattern | Keep the familiar pattern when removing it makes people guess. Simplify inside the convention. |
| **Hick against discoverability**: fewer options on screen against hiding things | Group before you hide. Hide only what is rare, and keep a visible way in. |
| **Fitts against density**: big, spaced targets against fitting more on screen | Spend size on the frequent targets. Keep rare ones small, but not below 24 by 24 CSS px. |
| **Von Restorff against Occam and Selective Attention**: emphasis against calm | One emphasized thing per view. Every extra highlight weakens the others. |
| **Tesler against Occam**: a simple surface against hidden complexity | Say who carries the complexity. Defaults and automation need an override. |
| **Postel against clean data**: accepting anything against validity | Be liberal in the interface, strict in the data. Normalize in code, never by asking the person to reformat. |
| **Doherty against Tesler**: fast response against work done | Acknowledge at once, show progress honestly, and never fake speed. |
| **Pareto against edge cases**: serve the common path against everyone | Optimize the common path, but keep accessibility and error recovery for all. |
| **Aesthetic-usability against honest review**: it looks good against it works | Test on tasks, not on preference. Treat a polished design as a reason to look harder. |
| **Zeigarnik, goal-gradient and peak-end against ethics**: motivation against manipulation | Use them to help people finish what they came to do. Fake progress, invented urgency and nagging are out. |
