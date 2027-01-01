# Decisions

Where this file and the PRD differ, this file wins.

| Area | Decision |
|---|---|
| Ownership | A repository has an owner user. Its organization is optional. |
| AI jobs | Celery workers run long AI jobs. FastAPI starts and reports on them. |
| Database | Only Django creates and changes tables. |
| Extra tables | Add GitHub connections, live events, review findings and audit logs. |
| Index versions | Code files and chunks link to an indexed commit. |
| Sandbox | Install dependencies with limited network, then run tests with none. |
| GitHub access | Use a GitHub App, so users choose which repositories to share. |
| Pull requests | Build them last, after approval works. |
| Evaluation | Each benchmark task lists the correct files. Start with 10 tasks, then grow to 50. |
| Database hosting | Neon, because Render's free database expires after 30 days. |
| Accounts | Users log in by email, stored in lowercase. |
| Where search runs | In the main API, not in the AI service. The free plan can't keep a third server awake, and there is less to go wrong. |
| Reading strangers' code | In a separate process with limits on memory and time, no secrets, and no way to write files. |
| Background work | A thread in the API for now, because the free plan has no worker. Work lost in a restart is noticed after 5 minutes. Celery replaces this when there is a worker. |
| Limits | 3 projects per user, 100 in total, 2 million characters per project. |
| Test files | Their score counts 30%, unless the question is about tests. On two full projects, the right file then came first 18 times in 28 instead of 7. |
| Code splitting | Python's own parser splits code by function and class, so nothing is cut in half. |
| Search by words | BM25, written in plain Python. A word in a name counts four times as much as in the body. |
| Search by meaning | Google's `gemini-embedding-2` with 768 numbers per text, behind an interface so it can be replaced. Public code only, because the free plan may use what it is sent. The website says so. |
| Grouping code | Neighbouring functions are sent together, up to 6,000 characters. Google's free plan stopped after about 1,000 texts a day, and one text per function would use that up on a single project. |
| Saved vectors | In PostgreSQL as plain bytes, found by the code itself, so the same code is sent once. pgvector is worth it when projects get much bigger. |
| Daily limits | 600 texts of code and 300 questions a day, below Google's own limit. After that, search uses words. |
| Combining searches | Meaning decides the order. Code named in the question comes first. Words order the pieces inside a group. |
| If the AI service fails | Search continues with words only. |
| Search quality | Normal tests ask 28 questions by words. The "Search quality" workflow asks 68 questions by words, meaning and both, and someone has to start it. |

## Search results, 1 January 2027

68 questions about Starlette and Uvicorn:

| Search | Right file first | Right file on the page (8 results) |
|---|---|---|
| Words | 37 | 51 |
| Meaning, in groups | 55 | 63 |
| **Meaning, named code first (used)** | **58** | **64** |

Without groups, the two searches voting together put the right file first 55 times and in the first five files 66 times, but that needs about eight times as many requests.

The final choice was made after seeing the results of both projects, and the questions were written by hand. Real bug reports may be harder, so measure again with new projects.
