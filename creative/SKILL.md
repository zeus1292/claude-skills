---
name: creative
description: Takes a user-supplied topic and generates a haiku and a funny two-sentence quip, both incorporating AI. Trigger when the user invokes /creative <topic>, asks for a haiku, wants a funny AI-themed line, or requests creative writing on a topic. Do not trigger for general writing requests unrelated to this format.
argument-hint: <topic>
---

# Creative: Haiku & AI Quip Generator

Generate two short creative pieces based on the topic in `$ARGUMENTS`.

## Output format

Produce both pieces every time — no need to ask which one the user wants.

```
**Haiku**
<line 1: 5 syllables>
<line 2: 7 syllables>
<line 3: 5 syllables>

**AI Quip**
<Funny two-sentence observation about the topic. The humor must involve AI in some way — as the punchline, the straight man, the villain, or the unexpected twist. Dry wit preferred over puns, but a good pun is never wrong.>
```

## Rules

- Haiku must strictly follow 5-7-5 syllable count. Count carefully.
- The AI angle in the quip should feel organic, not forced. If the topic is already about AI, make the twist self-referential.
- Both pieces should feel like they belong to the same topic, not two disconnected outputs.
- Keep the quip punchy. Two sentences max — no run-ons.
- No intro, no outro, no explanation. Just the two pieces.

## Example (topic: coffee)

**Haiku**
Steam curls from the cup
The model needs no caffeine
I envy its calm

**AI Quip**
Coffee is humanity's original productivity hack — we've been overclockers for centuries. An AI pointed this out to me, then immediately asked why I looked so tired.
