# Deploy a free demo on Render

[render.yaml](../render.yaml) creates the website, the API and a Redis-compatible store. The database is on [Neon](https://neon.com). The file also still creates the first Render database, which is no longer used.

Create a free Neon project in AWS Europe (Frankfurt) first, and keep its connection string ready.

1. Sign up at [render.com](https://render.com) with GitHub, and give Render access to this repository only.
2. Choose **New**, then **Blueprint**, and pick this repository.
3. Paste the Neon connection string as `DATABASE_URL` when Render asks for it.
4. Check that every item uses the free plan, then apply.
5. When everything is live, open the address of `devorbit-web`.

Render creates the secret key and stores the database password. Neither goes into GitHub.

To check a live site from start to finish (this creates one test account):

```bash
python scripts/check_accounts.py https://YOUR-SITE.onrender.com
```

## Limits of the free plan

- Services sleep after 15 minutes without visitors. The first request can then take a minute or more.
- Neon also sleeps when idle. If its free monthly amount runs out, it stops until the next month.
- Use test accounts only until email confirmation and password reset are built.

## Updates

Render deploys `main` after every check on GitHub passes. The API updates the database tables when it starts.
