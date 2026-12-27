"""Public read-only simulator. All records and policies are fictional."""

from fastapi import FastAPI

app = FastAPI(
    title="Policy Desk",
    description="Explore fictional wire reviews. No bank connection or payment execution.",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "simulation"}
