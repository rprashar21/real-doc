# Unit notes template (guided tutorial)

Status: proposed on Unit 4.6. Refine before applying to other units. Skip any section that does not fit the topic.

1. **The problem.** A concrete situation in our app. What is hard with what we have. "By the end you will..."
2. **Intuition.** Plain language. One analogy, then the real mechanism, then where the analogy stops.
3. **Do we need this?** Why, when, the simpler alternative, what it costs, when to choose something else.
4. **How it works.** One diagram or annotated example: what goes in, what happens inside, what comes out.
5. **Build it.** A tiny dataset you can read in full. Small steps. Each says what changes and why.
6. **Inspect it.** Real records, vectors, metadata and results. Label each as original, derived, stored, retrieved or sent to the LLM.
7. **Experiments.** Predict first, then the result, then the reason. Pick one that exposes a mechanism or a real failure.
8. **To production.** Scale, concurrency, failures, privacy, updates, evaluation. Essential vs optional. The measurement that would justify more complexity.
9. **Check yourself.** Recap, 2 to 3 design questions, one coding task, a 30-second interview answer.
10. **Footer.** Optional extension, process notes ("how this unit was built"), Not tested, Sources.

## Rules
- **Every notes.md opens with "What is RAG?"** before section 1. Spell out the full form (Retrieval-Augmented Generation), break it into its three words, then a plain explanation. Add a short "Terms you will meet later" list only if the unit uses terms not yet defined.
- Output is **ran** (executed) or **illustrative**. Never imply code ran when it did not.
- Python notes (`> **Python note:**`) and Java parallels (`> **Java parallel:**`): one or two lines, only where the syntax is new.
- Define a term before using it. Carry one example through the unit.
- Do not treat the more advanced option as the better one. Say what would change the recommendation.
- No em dashes, no emojis, no hype. Link primary docs for version-sensitive APIs.
- Keep a runnable script per unit that produces every "ran" block.
