# Plan: webpage to Markdown script

Goal: given one URL, fetch the page and save its main content as a `.md` file.

## Assumptions (change if wrong)
- One URL per run, passed as a CLI argument.
- Static HTML pages. JavaScript-rendered pages are out of scope for v1.
- Output goes to `data/<slug-from-title>.md`.
- Libraries: `trafilatura` (fetch, extract main content, output Markdown). `httpx` only if we need custom headers or timeouts.

## Tasks
- [ ] Add `trafilatura` to `pyproject.toml` (`uv add trafilatura`)
- [ ] Create `scrape_page.py` in the project root, same style as `main_rag_01.py`
- [ ] `fetch(url)`: download HTML, fail with a clear message on network error or non-200
- [ ] `extract(html)`: return Markdown plus metadata (title, source URL, date if found)
- [ ] Write the front matter (title, source, date) above the body, so the RAG loader can use it for citations
- [ ] `save(markdown, title)`: slugify the title, create `data/` if missing, write the file
- [ ] Handle empty extraction (login walls, JS-only pages): exit with a message, write no file
- [ ] Run against the URL you provide and check: headings, lists, tables and links survive; nav and footer are gone
- [ ] Summarise what changed

## Out of scope
- Crawling multiple pages, JS rendering, auth, feeding the output into `main_rag_01.py`

## Open question
- Who writes the code: you or me? Default if no answer: I write it, you review.

---

# Plan: `build-journal` skill (user-level, ~/.claude/skills/build-journal/)

Goal: one command reports what we built, learned, can improve, and should build next.

## Tasks
- [x] Create `scripts/snapshot.sh`: last commit + recent log, uncommitted work, docs discovery, health checks, journal tail
- [x] Create `references/production-gaps.md`: checklist tagged by business value
- [x] Create `SKILL.md`: triggers, workflow, fixed output template (Where we are, Built, Learned, Improve, Next, Your call)
- [x] Test script in rag-doc, a non-rag git repo, and a non-git dir
- [ ] Invoke the skill in rag-doc and check output structure is simple and consistent
- [ ] Summarise what changed
