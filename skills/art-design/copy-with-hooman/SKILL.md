---
name: copy-with-hooman
description: "Get a page's long-form copy from a human, never the model. Plans the sections, then asks for all the writing at once on a page they type into. Use for landing, about, product or story pages, or when the writing sounds like AI."
---

# Copy with hooman

Page copy written by a model sounds like every other page. So a human writes it: the opening, the story, the explanations, the argument. You plan the page, ask for all of it once, and set their words exactly as they wrote them.

This is for the writing on a page, the parts people read. Buttons, labels, errors and other component text are not worth a person's time here. Handle those as usual.

## The rules

- **No drafts.** Never offer wording, options or an example sentence, and never show them text a model wrote.
- **No edits.** Set what they wrote as they wrote it. Mention a suspected typo; do not fix it.
- **No filling in.** A section they left blank stays out of the page, and you say so.

## 1. Plan the sections

Ask for as little writing as the page can work with. Three sections someone cares about beat eight they have to fill. Drop any section that a picture, a demo or the product itself would do better. If the `show-dont-tell` skill is installed, use it here.

For each section that is left, write a brief:

- `id`: a short name in letters, digits and hyphens.
- `job`: what a reader should know, feel or do after it, in one sentence. Say the job, not the words.
- `facts` (optional): true things they may want at hand, such as a date, a number or a customer's name. Never invent one.
- `words` (optional): a rough length, when the design needs one.

## 2. Ask once

Save this as one HTML file with your sections in `request`. Change nothing else.

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page copy</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#14151a);--ink:light-dark(#15161b,#f0f0f3);--soft:light-dark(#5c606c,#a4a8b5);--line:light-dark(#d9dbe2,#30333d);--blue:light-dark(#1746e0,#9db6ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0 auto;padding:40px 20px 0;max-width:1080px;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
h1{margin:0 0 32px;font-size:18px}
section{display:grid;gap:12px 48px;padding:32px 0;border-top:1px solid var(--line)}
.brief{color:var(--soft)}
.brief p{margin:0 0 8px}
.brief ul{margin:0;padding-left:18px}
textarea{display:block;width:100%;padding:8px 0;border:0;background:none;color:inherit;font:20px/1.6 Charter,Georgia,serif;field-sizing:content;resize:vertical}
textarea::placeholder{color:var(--soft);opacity:.7}
textarea:focus-visible{outline:0;box-shadow:-3px 0 var(--bg),-5px 0 var(--blue)}
.heading{font-size:34px;line-height:1.2;font-weight:700}
.body{min-height:9em}
footer{position:sticky;bottom:0;display:flex;justify-content:space-between;align-items:center;padding:12px 0;background:var(--bg);border-top:1px solid var(--line)}
button{min-height:44px;padding:0 22px;border:0;border-radius:6px;background:var(--blue);color:var(--bg);font:650 16px system-ui,sans-serif}
button:focus-visible{outline:3px solid var(--ink)}
#reply{font:14px/1.5 ui-monospace,monospace;height:200px;field-sizing:fixed}
@supports(field-sizing:content){textarea{resize:none}}
@media(min-width:800px){section{grid-template-columns:240px 1fr}}
</style>
<h1 id="title"></h1>
<main id="sections"></main>
<textarea id="reply" readonly hidden aria-label="Reply"></textarea>
<footer><span id="count"></span><button id="copy">Copy</button></footer>
<script>
const request = {
  title: "About page",
  sections: [
    { id: "opening", job: "A stranger understands what this is and why it exists.", facts: ["Started in 2021"], words: 60 },
  ],
};

const byId = id => document.getElementById(id);
const make = (tag, properties, ...children) => {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
};

// Writing survives a reload, and an edit to the briefs, for as long as the ids stay the same.
const draftKey = 'copy-with-hooman:' + request.title;
let draft = {};
try { draft = JSON.parse(localStorage.getItem(draftKey)) ?? {}; } catch { /* storage is blocked */ }

const wordsIn = text => text.split(/\s+/).filter(Boolean).length;

function box(id, part) {
  const key = `${id}.${part}`;
  const input = make('textarea', { id: key, className: part, rows: 1, value: draft[key] ?? '', placeholder: part === 'heading' ? 'Heading' : '…', ariaLabel: `${id} ${part}` });
  input.addEventListener('input', () => {
    draft[key] = input.value;
    showCount();
    try { localStorage.setItem(draftKey, JSON.stringify(draft)); } catch { /* storage is blocked */ }
  });
  return input;
}

function showCount() {
  const boxes = [...document.querySelectorAll('section textarea')];
  byId('count').textContent = `${wordsIn(boxes.map(input => input.value).join(' '))} words`;
}

byId('title').textContent = request.title;
for (const { id, job, facts = [], words } of [...request.sections, { id: 'notes', job: 'Anything about the page itself.' }]) {
  const brief = make('div', { className: 'brief' }, make('p', { textContent: job }));
  if (facts.length) brief.append(make('ul', {}, ...facts.map(fact => make('li', { textContent: fact }))));
  if (words) brief.append(make('p', { textContent: `~${words} words` }));
  const writing = make('div', {}, ...(id === 'notes' ? [] : [box(id, 'heading')]), box(id, 'body'));
  byId('sections').append(make('section', {}, brief, writing));
}
showCount();

byId('copy').addEventListener('click', async () => {
  const written = [...document.querySelectorAll('section textarea')].filter(input => input.value.trim());
  byId('reply').value = written.map(input => `=== ${input.id} ===\n${input.value}`).join('\n\n');
  byId('reply').hidden = false;
  byId('reply').select();
  try {
    await navigator.clipboard.writeText(byId('reply').value);
    byId('copy').textContent = '✓';
  } catch { /* the reply is selected, ready to copy */ }
});
</script>
```

Publish it as a private artifact, attach it, or open it in their browser. Tell them in one sentence that the button copies their writing to paste back to you, then stop until they do. Do not repeat the briefs in the chat.

If you cannot make a page, send the briefs as one numbered message and ask for all the writing in one reply.

## 3. Set their words

Their reply marks each piece with `=== opening.heading ===` or `=== opening.body ===`. Blank ones are missing. Keep their paragraphs and line breaks, and escape only what the code needs. When you are done, search the code for each paragraph and confirm it matches word for word.

Let the design fit the writing. If a piece runs long, change the layout. If it still cannot work, ask for a new version of that one piece and say what broke.

Read `notes` first. It is usually about the page, and may remove a section.

## In a pull request or a review

- **Opening one**: get the writing before you open it, and say in the description which sections a human wrote and which are missing.
- **Reviewing or judging one**: say what is wrong with a passage, and never supply the new one. If the writing is what holds a grade down, stop and send those sections back with this page. Put the finding in `job`.
