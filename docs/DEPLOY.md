# Deploy a free demo on Render

[render.yaml](../render.yaml) creates the website, the API, a PostgreSQL database and a Redis-compatible store.

1. Sign up at [render.com](https://render.com) with GitHub, and give Render access to this repository only.
2. Choose **New**, then **Blueprint**, and pick this repository.
3. Check that all four items use the free plan, then apply.
4. When everything is live, open the address of `devorbit-web`.

Render creates the secret key and connects the database. No password goes into GitHub.

To check a live site from start to finish (this creates one test account):

```bash
python scripts/check_accounts.py https://YOUR-SITE.onrender.com
```

## Limits of the free plan

- Services sleep after 15 minutes without visitors. The first request can then take a minute or more.
- The database has no backups. It expires 30 days after it is created.
- Use test accounts only until email confirmation and password reset are built.

## Updates

Render deploys `main` after every check on GitHub passes. The API updates the database tables when it starts.
