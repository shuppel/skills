---
name: ui-copy
description: Grade the words in an interface, such as buttons, headings, labels, empty states, errors and notifications, on clarity in the moment, truth, voice, economy and consistency. Use when reviewing UI strings in a product, a design or a pull request.
---

# UI copy rubric

Grades the words a person reads while using an interface, seen where they appear. It does not grade layout (use the design rubric) or long prose (use the writing rubric). A grader says what is wrong with a string and stops there: the rewrite belongs to a human, through the [copy-with-hooman](../skills/engineering/copy-with-hooman/SKILL.md) skill.

## Gates

- **A string says something false about what happened or what will happen**: cap at D.
- **Placeholder text is still showing**: cap at D.
- **No human wrote or chose the words** (no `.copy/` record, and nobody can say who did): cap at C.

## Criteria

### 1. Clarity in the moment (core)

Does the person know what happened, and what to do now?

Evidence: open each state and read only the words. For every button, say what pressing it does. For every error, say what went wrong and how to get past it. Mark each one you had to guess.

- **S** The words answer the question the person has at that moment, including the one they would have asked next. Nobody would stop to think.
- **A** Every control says what it does, and every message says what happened and what to do. Nothing needs a guess.
- **B** Clear on the main path. One or two strings in side states, such as an empty view or a rare error, leave a small question.
- **C** Usable, but some controls need context to understand ("Submit", "Continue"), or errors name the problem and not the way out.
- **D** The person has to try things to learn what they do, or errors are codes and apologies.
- **F** The words lead the person to the wrong action.

### 2. Voice (core)

Does it sound like someone in particular, talking to this person?

Evidence: cover the logo and read the strings aloud. Mark each one that could appear unchanged in any other product. Look for the habits of generated text: "seamlessly", "Oops!", "You're all set", paired adjectives, needless exclamation marks.

- **S** You would know the product from its words alone, and the voice still steps back when the moment is serious.
- **A** One recognizable voice throughout, matched to the moment. Hardly a string could be lifted into another product.
- **B** A consistent and suitable tone. Several strings are stock, but none sound wrong.
- **C** Correct and anonymous. Most strings are what any product, or any model, would say.
- **D** The tone fights the moment, such as cheer on a failure, or changes from screen to screen.
- **F** The tone insults or alarms the people it is for.

### 3. Economy

Is each string as short as its job allows?

Evidence: delete words from each string until the meaning breaks, and count what came off. Look for text that repeats what the screen already shows.

- **S** Nothing can come out, and at least one string that most products would have is rightly absent.
- **A** Every word is doing something. Headings and the text below them say different things.
- **B** Mostly tight. A few strings carry a spare clause or a needless "please" or "successfully".
- **C** Wordy in places, or helper text repeats its label.
- **D** Paragraphs where a line would do, so people skip the part that matters. Or so clipped that meaning is lost.
- **F** The needed words cannot be found, or are not there.

### 4. Consistency

Is one thing called by one name?

Evidence: list each object and action with every word used for it, across the change and the screens around it. Check case, punctuation, and that a button and the message after it use the same verb.

- **S** The vocabulary teaches the product. Learn a word once and it holds everywhere, down to the notification and the email.
- **A** One name per thing and one style of case and punctuation, matching the rest of the product.
- **B** Consistent within the change. A slip or two against the product around it.
- **C** Two names for one thing somewhere a person would notice, or mixed case and punctuation.
- **D** Names shift between screens, so it is unclear whether two things are the same.
- **F** The same word means different things in places where a mistake costs something.

### 5. Fit

Do the words hold up with real data, small screens and assistive technology?

Evidence: try zero, one and many, a very long name, and a 360px screen. Listen to the labels with a screen reader, or read the accessibility tree. Check what a translator would receive.

- **S** Every case reads as if it were the one the string was written for, on the screen and read aloud.
- **A** Counts, long values and small screens all read correctly. Unlabeled controls have spoken names that make sense alone.
- **B** Reads correctly with ordinary data. One edge, such as a count of one, is awkward.
- **C** "1 items", a clipped label, or several links that are all read out as "Learn more".
- **D** Common data breaks the sentence, or important controls have no spoken name.
- **F** With real data the text cannot be read or is wrong.

## Climbing

None of these moves is the grader's to make. Send the strings back to a human with the finding as the note, all in one request.

- **C to B:** return every string that needed a guess, with what the person would be wondering at that moment. Ask again for the states nobody wrote.
- **B to A:** return the strings that could belong to any product, and show a few of the product's best strings beside them. Settle one name for each thing.
- **A to S:** ask which strings could disappear if the design did more of the work, and what this product would say here that no other would.
