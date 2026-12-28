---
name: copy-with-hooman
description: Get UI copy written by a human instead of the model. Collects every string an interface needs, asks for all of them at once on a page where the person types into a live preview, then puts their exact words in the code. Use when building or changing a UI that needs new or reworded buttons, headings, labels, empty states, errors, tooltips, notifications or onboarding text, when the user says the copy is bad, generic or sounds like AI, and when opening, reviewing or judging a pull request that adds or changes UI strings.
---

# Copy with hooman

Models write bad UI copy. It is fluent, generic, and sounds like every other product. So the split here is fixed: **you find the strings and explain them, the human writes them, you put them in the code unchanged.**

Ask once. A person will happily write twelve strings in five minutes on one page. They will not answer twelve questions in a chat.

`SKILL_DIR` below means the directory containing this file.

## The rules

- **Never offer your own wording.** No drafts, no options, no "something like". A suggestion anchors the person, and they end up approving model copy. Describe the moment instead.
- **Never edit what they wrote.** Not the case, the punctuation or the grammar. If something looks like a typo, use it as written and mention it in your report.
- **Never fill a gap.** A string they left empty stays open, and you say so. Silence is not approval.
- **Ask once per piece of work.** Finish the interface first, with every state it has, so that the strings are all known.
- **Never show them a model's wording.** That includes strings an agent already put in the code or the diff. Describe what each one is for, and leave the words out.

Skip this for text nobody using the product reads: logs, code comments, test fixtures, developer-only errors.

## 1. Build with placeholders

Build the interface before asking. Where a string is needed, put a plain description in brackets, such as `[button: send the invites]`, so that nobody mistakes it for finished copy. Leave existing strings alone.

Then list every string the change adds or needs reworded. The ones that get forgotten are the states: empty, loading, error, success, disabled, confirmation, and the singular and plural of anything counted. Include text that is heard and not seen, such as `aria-label` and `alt`.

## 2. Write the request

One JSON file per piece of work, at `.copy/<feature>.copy.json` in the project. A full example is `SKILL_DIR/assets/example.copy.json`.

```json
{
  "title": "Words for inviting teammates",
  "audience": "Workspace admins in their first week. Most have never invited anyone.",
  "screens": [
    {
      "name": "Invite dialog",
      "preview": "<style>...</style><h2 data-copy='invite-title'></h2><input data-copy='email-hint' data-copy-attr='placeholder'>",
      "slots": [
        {
          "id": "invite-title",
          "role": "Dialog title",
          "where": "src/InviteDialog.tsx:14",
          "context": "First thing they read after pressing Invite. {count} seats are left on their plan.",
          "placeholders": { "{count}": "3" },
          "max": 40
        }
      ]
    }
  ]
}
```

| Slot field | |
|---|---|
| `id`, `role` | A short unique id, and what the string is in the person's terms: "Error under the email box", not `errMsg2`. |
| `where` | The file and line the string lives in. Use the locale file if there is one. |
| `context` | When someone sees it, what just happened, and what happens next. One to three plain sentences. This is the whole of your contribution, so spend your effort here. |
| `current` | Optional. The words there today, only when a human wrote them, so that they can be kept. If you cannot tell who wrote them, leave this out. |
| `placeholders` | Optional. Each value the code fills in, with a realistic sample. |
| `max` | Optional. The characters that fit, when the layout has a real limit. |
| `note` | Optional. Why a string has come back, when it was judged or rejected before. |

**The preview** is what makes good copy possible, because words are written to fit a place. Give each screen a small HTML fragment that looks like the real one: its real colors, type and sizes, with inline styles or a `<style>` block. Put `data-copy="<id>"` on each element that holds a string, and add `data-copy-attr="placeholder"` when the string is an attribute. The element's text is replaced as the person types. Scripts are removed, and images must be inlined as `data:` URIs. Show each state that has strings, stacked if need be. `html` and `body` selectors do not apply inside it.

## 3. Ask

Pick by where the person is.

**Same computer as you.** Run this in the background, because it waits up to an hour (`--minutes` changes that):

```bash
python3 SKILL_DIR/scripts/copy_form.py serve .copy/invite.copy.json
```

It opens the page in their browser and prints the address. When they send, the answers are saved into the same file and the command exits 0. It exits 1 if nobody answered.

**Anywhere else**, such as a cloud session, a chat, or a teammate:

```bash
python3 SKILL_DIR/scripts/copy_form.py render .copy/invite.copy.json -o invite-copy.html
```

Publish or attach that one file, and stop there until they reply. Sending gives them a block of text to paste back to you. Save it exactly as pasted, then:

```bash
python3 SKILL_DIR/scripts/copy_form.py accept .copy/invite.copy.json reply.json
```

Tell them what the page is for and how many strings it has, in one sentence. Do not list the strings in the chat as well.

If Python or a browser is not available, send one message with every string numbered, each with its role and context, and ask for all the answers in one reply.

## 4. Put their words in the code

Each slot now has a `status`: `written`, `kept` (they chose the current words) or `open`. Copy each `answer` in exactly, escaping only what the language needs. Read `message` too, since it is often about the design: "this button shouldn't exist" is worth more than a label. Then check:

```bash
python3 SKILL_DIR/scripts/copy_form.py verify .copy/invite.copy.json
```

It prints a table of every string, who wrote it, and whether it is in the file named by `where`. It exits 1 if one is missing. A string split by markup, or by a plural rule, can be reported missing when it is there, so read those lines yourself. If a string moved, update its `where`.

If their words do not fit the layout, change the layout, or ask again with a `note` saying what broke. Do not trim the words.

## In a pull request

**Opening one.** Ask before you open it, so that reviewers see real words. Commit the `.copy/` file with the code, because it is the record of who wrote what. Put the table from `verify` in the description under a `## Copy` heading. If strings are still open, keep the pull request a draft and name them at the top.

**Reviewing one.** Look through the diff for strings a user will read. Any that no `.copy/` file covers have no known author. Say so in one comment that lists them, not one comment per string, and do not suggest replacements. If you were asked to fix the pull request, build one request for all of them and send the page. Leave out `current`, since nobody knows who wrote the text in the diff.

## When judging

A judge may say what is wrong with a string. It may not write the next one.

Grade with the `ui-copy` rubric through the [apply-rubric](../../productivity/apply-rubric/SKILL.md) skill, if they are installed. For each string that falls short, start a new request with the finding as its `note`, and their words as `current` if a human wrote them, such as "This says the invite failed, but not that the address was the problem." Then send one page with only those strings. If they keep their own words, that settles it.

The same holds inside any loop that revises until a score is reached: when the thing holding the score down is the copy, stop and ask. Do not reword and re-grade.

## Report back

Say how many strings they wrote, how many they kept, and which are open. Quote nothing back to them except a suspected typo. Link the pull request.
