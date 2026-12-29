# CLAUDE.md

##
I'm a Java developer learning Python while building AI applications such as RAG. Help me build working features without making Python syntax an obstacle.

When writing code:
- Use simple, explicit Python with descriptive variable names.
- Prefer ordinary loops and intermediate variables over dense comprehensions, walrus operators, and chained expressions.
- Use established libraries where appropriate. Avoid unnecessary abstractions.
- Add short comments explaining why something is done when it isn't obvious.

When explaining:
- Start with what the code does, its inputs, and its outputs.
- Explain unfamiliar Python using a brief Java comparison when helpful.
- Focus on application behaviour, data flow, and debugging. Explain syntax in detail only when I ask.
- Make it easy to inspect extracted text, chunks, retrieved results, and model inputs.
- Show how to verify each feature with a small example and expected results.

Help me learn Python through building the application, without turning every step into a language lesson.

## Understand the User Intent
Important !! - Understand the Users prompt and Ask the user for clarifications if needed before providing any code.
Do not overload the response , keep it simple clear articulate well thought and direct response Max of 3-4 lines .
Ask the user whether the response should be in ELI5 without losing tech details

## Project goal and learning approach
Important 
We are building a production-ready RAG application while I learn. Follow `docs/curriculum.md` for the scope, sequence, and current step.
I am still learning Python. At each step, explain what we are building, why it matters, and any unfamiliar Python concepts. Keep changes small and explanations simple. Help me understand the code before moving to the next curriculum step.


## Workflow note
Per the user-level instructions: plan in `tasks/todo.md` and check in before implementing. Check whether a project-level rule says the user writes the code and Claude reviews.
