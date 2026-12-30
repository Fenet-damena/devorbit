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
| Code splitting | Python's own parser splits code by function and class, so nothing is cut in half. |
| Search by words | BM25, written in plain Python. A word in a name counts four times as much as in the body. |
| Search quality | Tests ask 28 questions about two real projects, and fail if the right file leaves the first five too often. |
