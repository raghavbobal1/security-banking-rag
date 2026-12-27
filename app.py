"""Public read-only simulator. All records and policies are fictional."""

from fastapi import FastAPI, HTTPException

from cases import CASES, WireCase

app = FastAPI(
    title="Policy Desk",
    description="Explore fictional wire reviews. No bank connection or payment execution.",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "simulation"}


@app.get("/api/cases")
def cases() -> tuple[WireCase, ...]:
    return CASES


@app.get("/api/cases/{case_id}")
def case_detail(case_id: str) -> WireCase:
    for case in CASES:
        if case.case_id == case_id:
            return case
    raise HTTPException(404, "Unknown demo wire")
