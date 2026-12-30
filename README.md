# DevOrbit AI

DevOrbit AI is a platform that helps developers fix issues in Python repositories. It will find the relevant code, write a patch, run the tests, and wait for a person to approve the result.

**Status:** early development. The foundation is in place; accounts and AI features are not built yet.

## Structure

| Folder | What it is |
|---|---|
| `frontend/` | Website (Next.js, TypeScript, Tailwind CSS) |
| `backend/` | Main API, accounts and database (Django, PostgreSQL) |
| `ai-service/` | AI service (FastAPI) |
| `docs/` | [Product requirements](docs/PRD.md) and [decisions](docs/DECISIONS.md) |

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

1. Copy `.env.example` to `.env`.
2. In `.env`, set `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`. Use only letters, numbers, `-` and `_` in the password.
3. Start everything:

   ```bash
   docker compose up --build
   ```

Then open:

- Website: http://localhost:3000
- API health: http://localhost:8000/api/v1/health
- AI service health: http://localhost:8001/health

## Test it

GitHub Actions runs every check on each push to `main` and on pull requests. The commands are in [ci.yml](.github/workflows/ci.yml).

Never commit `.env`. It holds your secrets.
