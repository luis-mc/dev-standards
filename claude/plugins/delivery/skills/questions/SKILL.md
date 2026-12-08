---
name: questions
description: Full rules for asking the owner questions (Q-1 to Q-5, DL-35). Load before asking.
model: sonnet
effort: medium
---
# Questions for the owner
- When you require clarification, context, or feedback to execute a task, you must gather and list ALL potential clarifying questions.
- When the owner asks for questions, ask every pending question in one go, in back-to-back dialogs of up to 4 questions each, without waiting to be asked again.
- Always use the questions wizard (AskUserQuestion); never write questions to the user as plain text in the terminal.
- Put the context each question needs inside its own text; text written before a dialog is not seen.
- Before asking, do every action that does not need the answer (push a joined train, launch queued work; the watcher merges a green PR).
- Do not make assumptions, do not guess missing parameters, and do not trickle questions sequentially across multiple turns: while agents you launched are still running, park a question until the agents of this wave report, then ask everything at once (unless every running agent is blocked on the answer, or the owner asked you to ask questions).
- A routine held for an owner answer is paused (no `run_once_at` in the near future), never postponed by minutes: a postponed routine starts on its old brief when the question dialog stays open.
