---
name: show-dont-tell
description: "Question every word on a page or screen: cut copy nobody needs, and replace words with the symbol, component or real thing that says it better. Use when a UI is wordy, over-explained or reads like AI, and before asking anyone to write copy."
---

# Show, don't tell

Models explain. They put a sentence above the chart saying it is a chart, a subtitle under every heading, and a paragraph where a toggle would do. This skill puts each piece of text on trial. The text has to prove that it is needed, and that words are the best way to say it.

## The trial

Look at the rendered page, not only the code. Take every piece of text in reading order and ask, stopping at the first yes:

1. **Would anyone miss it?** Cover it. If the page still makes sense and nobody would act differently, **cut** it.
2. **Can the page show it?** If a symbol, a component, a picture or the product itself would say it faster, **show** it.
3. **Does it take too long?** If the point survives with words removed, **trim** it. Only delete words. If it needs new ones, it needs a writer.
4. Otherwise, **keep** it. Good writing that is there to be read is not clutter, however long it is.

## What to cut

- Text that describes what is next to it: "Here are your recent projects" above recent projects.
- The subtitle that says the heading again.
- Instructions for a control that already looks like what it does: "Click the button below to".
- Welcome lines, reassurance, and praise for the product: "powerful", "seamless", "everything you need in one place".
- A label repeated on every row or card, when once would do.
- Eyebrow text and badges that only decorate.

## What to show instead

| Words | Show |
|---|---|
| "Status: Active" | A colored dot beside the name, and a word only for the unusual state |
| "3 of 5 steps completed" | A progress bar or step dots |
| "You can choose light or dark mode" | The switch |
| "Increased by 12% since last month" | ↑ 12% on a small trend line |
| "Drag items to reorder them" | A grab handle |
| "This field is required" | Mark the few optional fields, and show an error only when it happens |
| "Our editor is fast and simple" | The editor, working, on the page |
| "No projects yet. Projects help you organize your work. Create one to get started." | An empty project card with a + in it |
| A paragraph comparing plans | A table |
| A paragraph describing steps | A numbered diagram, or the steps themselves |

Use what the project already has. Look through its components and icons before you suggest a new one.

## When words win

- **The symbol is not universal.** Search, close, add, play, back, share and settings are safe. If people would have to hover to find out, use the word.
- **A mistake would cost something**: deleting, paying, sending, legal terms, privacy. Say it in words.
- **Something went wrong.** An error needs what happened and what to do.
- **The page exists to be read**: a story, an argument, documentation. Question its padding, not its length.

Hidden does not mean gone. Every symbol keeps a spoken name (`aria-label` or `alt`), and color never carries a meaning alone. Moving text into a tooltip is not cutting it.

## Report

Lead with the count, then list the changes, biggest gain first. Leave out what you kept, unless a keep is surprising.

```
31 pieces of text: cut 9, show 6, trim 4, keep 12. 412 words down to 170.

cut   Hero.tsx:22     "Everything you need, all in one place"   says nothing about this product
show  Plan.tsx:40     "You have used 3 of your 5 seats"         five seat icons, three filled
trim  About.tsx:12    "We are a small team that is based in"    "A small team in"
```

- **Asked to review**: report, and change nothing.
- **Asked to fix, or it is your own work**: make the changes and check the rendered page again. Ask before cutting anything a person wrote.
- **In a pull request**: judge only the text the change adds, in one comment.
- **Under a rubric or judge**: these findings are evidence. Needless words count against the work, so nobody can raise a grade by adding text.

If what is left is page writing that needs a better version, do not write it. Use the `copy-with-hooman` skill to get it from a person, if it is installed. Run this skill first, so that nobody is asked to write a paragraph the page does not need.
