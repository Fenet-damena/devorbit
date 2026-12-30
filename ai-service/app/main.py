from fastapi import FastAPI

app = FastAPI(title="DevOrbit AI service", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"success": True, "data": {"status": "ok"}}
