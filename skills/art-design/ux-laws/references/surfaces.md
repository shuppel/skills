# Which laws matter for which surface

Start here to shortlist laws. Each surface lists the three to five laws that decide whether it works, what good looks like, and the usual failure. The rest of the catalogue still applies; scan it after this list, but spend your attention here.

Law names match the entries in `laws.md`. Pick the nearest surface if the screen is a mix, and use two if it really is two (a landing page with a sign-up form).

## Landing or marketing page

- **Laws**: Von Restorff, Hick, Occam, Serial Position, Selective Attention
- **Good**: One primary action, repeated at natural stopping points, and visibly the loudest thing on the page. The value is stated in the first screen. The order of sections follows the order of the visitor's doubts.
- **Usual failure**: Several equally loud calls to action. Navigation with a dozen links to the same pages. Key proof (price, results) in a banner-like strip that gets skipped.

## Sign-up, checkout or long form

- **Laws**: Miller (chunking), Working Memory, Postel, Parkinson, Goal-Gradient, Proximity
- **Good**: Only the fields the next step needs. Labels that stay visible. Related fields grouped and the groups separated by more space than the fields. Input accepted in any reasonable format. Errors shown beside the field with how to fix it. Progress shown honestly if there is more than one step.
- **Usual failure**: Placeholder text as the only label. Rejecting a phone number for spaces. A label sitting closer to the field above than to its own. Asking for data the system already has (Tesler).

## Navigation and information architecture

- **Laws**: Jakob, Mental Model, Hick, Serial Position, Pareto
- **Good**: Labels in the user's words. Conventional placement. A short top level, grouped by what people do, with the frequent items first and last. The current location is always visible.
- **Usual failure**: Navigation that mirrors the org chart. Internal product names as labels. A menu that is mostly items almost nobody uses.

## Dashboard or data-dense screen

- **Laws**: Cognitive Load, Pareto, Von Restorff, Chunking, Common Region, Similarity
- **Good**: The few numbers people act on lead, and they differ visibly from the rest. Related metrics share a region. Same kind of thing, same look. Detail is one step away, not on screen by default.
- **Usual failure**: Every tile the same size and weight. Fifteen colors. Charts that need a legend lookup to read. Alerts styled like every other card.

## Settings or preferences

- **Laws**: Hick, Chunking, Tesler, Mental Model, Occam
- **Good**: Grouped by what the person is trying to do, not by the code. Sensible defaults so most people never open it. Advanced options behind one clear step. Changes apply, or save, in an obvious way.
- **Usual failure**: One long page of toggles. Settings named for implementation. A setting for every decision the team did not want to make.

## Onboarding or first run

- **Laws**: Paradox of the Active User, Goal-Gradient, Cognitive Load, Peak-End, Zeigarnik
- **Good**: The first step is obvious and rewarding at once. Help appears in context, at the moment it is needed. The first success is celebrated plainly. A person who stops can resume.
- **Usual failure**: A five-screen tutorial before anything is possible. Asking for setup choices people cannot yet make. A first-run empty state with no next step.

## Empty, error and loading states

- **Laws**: Doherty, Peak-End, Postel, Mental Model, Paradox of the Active User
- **Good**: Loading states acknowledge the action at once and use skeletons for waits over about a second. Errors say what happened, in plain words, and what to do next. Empty states explain what belongs here and offer the first action.
- **Usual failure**: A bare spinner. "Something went wrong". An empty list with no hint. A blank "Success" as the last screen.

## Modal, confirmation or destructive action

- **Laws**: Fitts, Von Restorff, Working Memory, Similarity, Cognitive Load
- **Good**: The destructive button is named for what it does ("Delete 3 files"), separated from the safe one, and not styled as the primary action. The modal restates what is affected so nothing has to be remembered. Undo is offered where it can be.
- **Usual failure**: "OK" and "Cancel" buttons. A destructive button that is the loudest thing and sits where the thumb just was. A modal that interrupts a flow for something that needed no decision.

## Search and filtering

- **Laws**: Postel, Hick, Choice Overload, Doherty, Working Memory
- **Good**: Tolerates typos, case and word order. Shows results as the person types, within about 400 ms. Filters are visible and removable, and the active ones are shown. Zero results suggests what to try.
- **Usual failure**: Exact-match only. Filters hidden behind a click with no sign of which are active. A "no results" page with no way back.

## Mobile app screen

- **Laws**: Fitts, Jakob, Cognitive Load, Serial Position, Doherty
- **Good**: Primary actions within thumb reach, usually the lower half of the screen. Targets at least 44 by 44 with space between. Platform patterns for navigation and gestures. Instant feedback on touch.
- **Usual failure**: Key actions in the top corners. Icon-only tab bars with non-standard icons. Small close buttons on full-screen sheets.

## Table or long list

- **Laws**: Chunking, Uniform Connectedness, Similarity, Cognitive Load, Hick
- **Good**: Row separation (rules or banding) on wide tables. Numbers aligned for comparison. Column count limited to what the task compares. Sort, filter and search available when a list is long.
- **Usual failure**: Twenty columns of equal weight. Rows that cannot be followed across. Actions per row so many that they need a menu to find.
