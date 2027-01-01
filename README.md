# DevOrbit AI

[![CI](https://github.com/Fenet-damena/devorbit/actions/workflows/ci.yml/badge.svg)](https://github.com/Fenet-damena/devorbit/actions/workflows/ci.yml)

**Describe a bug in a Python project. Get back a tested fix to review.**

DevOrbit AI is being built to find the relevant code in a repository, write a patch, run the tests in an isolated sandbox, and explain what it did. A person approves every change before anything reaches GitHub.

> **Early development.** You can create an account, add a public GitHub project and search its code. The AI that writes fixes is not built yet.

## How it will work

```mermaid
flowchart LR
    A[Describe the issue] --> B[Find the relevant code]
    B --> C[Plan the fix]
    C --> D[Write a patch]
    D --> E[Run tests in a sandbox]
    E -->|Tests fail, limited retries| D
    E -->|Tests pass| F[AI review]
    F --> G{You decide}
    G -->|Approve| H[Open a pull request]
    G -->|Reject| I[Nothing changes]
```

## Progress

- [x] Foundation: website, API, AI service, database, automated checks
- [x] Accounts: register, log in, log out
- [x] Code search for Python projects, by words and by meaning
- [x] Add a public GitHub project and search it by words
- [ ] Search by meaning on the website
- [ ] Private GitHub projects
- [ ] AI agents that investigate and plan
- [ ] Sandbox for running tests safely
- [ ] AI agents that write, test and review patches
- [ ] Review screen: approve or reject
- [ ] Benchmarks and pull requests

## Built with

| Part | Technology |
|---|---|
| Website (`frontend/`) | Next.js, TypeScript, Tailwind CSS |
| Main API and code search (`backend/`) | Django, Django REST Framework, PostgreSQL, Redis |
| AI service (`ai-service/`) | FastAPI |

## Run it on your computer

You need [Git](https://git-scm.com/) and [Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Get the code:

   ```bash
   git clone https://github.com/Fenet-damena/devorbit
   cd devorbit
   ```

2. Copy `.env.example` to a new file named `.env`.
3. In `.env`, set `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` to long random values. Use only letters, numbers, `-` and `_`.
4. Start it:

   ```bash
   docker compose up --build
   ```

5. Open http://localhost:3000.

The API health check is at http://localhost:8000/api/v1/health, and the AI service's is at http://localhost:8001/health.

This setup is for local development only. To put a demo online, see [Deploy](docs/DEPLOY.md).

## Try code search

This searches by words. It reads Python code without running it, and needs no AI. You need Python 3.13. From the `backend` folder:

```bash
python -m code_search . "too many login attempts"
```

## Security

DevOrbit will run code from repositories it doesn't control, so security shapes the design.

**In place now**

- Passwords are stored as hashes, never as plain text.
- Login and registration attempts are limited.
- Requests that change data are checked to stop other websites forging them.
- API endpoints require login unless they are deliberately made public.
- Secrets stay in `.env`, which Git ignores.
- Every push is checked for known vulnerabilities in dependencies.
- Code from GitHub is never run. It is read in a separate process with limits on memory and time, and without any secrets.
- Each person can only reach their own projects.
- Local services accept connections only from your own computer.

**Required before the AI features launch**

- Untrusted code runs only in an isolated sandbox, with no secrets, no network during tests, and strict limits.
- Repository contents are treated as data, never as instructions to the AI.
- Nothing is sent to GitHub without a person's approval.

Found a security problem? Please follow the [security policy](SECURITY.md) and don't post the details publicly.

## Documentation

- [Product requirements](docs/PRD.md)
- [Technical decisions](docs/DECISIONS.md)

## Author

Built by [Fenet Damena](https://github.com/Fenet-damena).
