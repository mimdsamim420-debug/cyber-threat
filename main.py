"""
PWNDORA TechScreen — FastAPI backend

Endpoints:
  GET  /api/health                  -> service check
  POST /api/tests/generate          -> recruiter pastes a JD, gets back a live test_id
  GET  /api/tests/{test_id}         -> candidate loads the quiz (answer keys stripped)
  POST /api/tests/{test_id}/submit  -> candidate submits answers + anti-cheat telemetry, gets graded
  GET  /api/demo-grade              -> static sample report (from mock_grade.json) for quick previews

Data model is intentionally simple (in-memory dict) — this is a hackathon-scope
backend, not a production grading service. Swap TESTS for a real DB later.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional
import json
import pathlib
import uuid
import datetime
import copy

BASE_DIR = pathlib.Path(__file__).parent
TEST_DATA = json.loads((BASE_DIR / "mock_test.json").read_text())
GRADE_TEMPLATE = json.loads((BASE_DIR / "mock_grade.json").read_text())

app = FastAPI(title="PWNDORA TechScreen API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store: test_id -> full test object (including answer keys)
TESTS: Dict[str, dict] = {}

# Maps a quiz domain to the PWNDORA catalog lab that trains it
DOMAIN_LAB_MAP = {
    "Networking & Protocols": {"lab_id": "LAB-102", "lab_name": "Network Traffic Analysis with Wireshark"},
    "Linux & Systems": {"lab_id": "LAB-101", "lab_name": "Linux Command Line & System Security"},
    "SIEM & Log Analysis": {"lab_id": "LAB-202", "lab_name": "SOC Operations: SIEM Log Analysis & Threat Hunting"},
    "Phishing & Email Analysis": {"lab_id": "LAB-203", "lab_name": "Phishing Email Analysis & Header Investigation"},
    "Web Application Security": {"lab_id": "LAB-201", "lab_name": "Web App Pentesting: SQLi & Cross-Site Scripting"},
    "Incident Response & Forensics": {"lab_id": "LAB-301", "lab_name": "Incident Response & Memory Forensics with Volatility"},
    "Active Directory & Identity": {"lab_id": "LAB-302", "lab_name": "Active Directory Exploitation & Defense"},
}

LAB_SCORE_THRESHOLD = 70  # below this domain %, recommend the matching lab


# --------------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------------
class GenerateTestRequest(BaseModel):
    jd_text: str
    role_title: Optional[str] = None


class IntegrityPayload(BaseModel):
    tab_switch_count: int = 0
    tab_switch_log: List[str] = Field(default_factory=list)
    paste_count: int = 0
    paste_log: List[dict] = Field(default_factory=list)
    copy_attempt_count: int = 0
    time_taken_seconds: int = 0
    auto_submitted: bool = False


class SubmitRequest(BaseModel):
    candidate_name: Optional[str] = "Anonymous Candidate"
    answers: Dict[str, str] = Field(default_factory=dict)
    integrity: IntegrityPayload = Field(default_factory=IntegrityPayload)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def public_test_view(test_obj: dict) -> dict:
    """Strip answer keys / grading keywords before the candidate ever sees them."""
    public_questions = []
    for q in test_obj["questions"]:
        pub = {k: v for k, v in q.items() if k not in ("answer", "keywords")}
        public_questions.append(pub)
    return {
        "test_id": test_obj["test_id"],
        "role_title": test_obj["role_title"],
        "duration_minutes": test_obj["duration_minutes"],
        "questions": public_questions,
    }


def grade_mcq(question: dict, given_answer: Optional[str]) -> bool:
    return given_answer is not None and given_answer == question.get("answer")


def grade_short_answer(question: dict, given_answer: Optional[str]) -> float:
    """Very lightweight keyword-overlap scoring for free-text answers.
    Real deployments would swap this for LLM-graded rubric scoring."""
    if not given_answer or not given_answer.strip():
        return 0.0
    text = given_answer.lower()
    keywords = [k.lower() for k in question.get("keywords", [])]
    if not keywords:
        return 0.0
    hits = sum(1 for k in keywords if k in text)
    needed_for_full_credit = max(1, len(keywords) // 3)
    return min(1.0, hits / needed_for_full_credit)


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "pwndora-techscreen-api"}


@app.post("/api/tests/generate")
def generate_test(req: GenerateTestRequest):
    if not req.jd_text or len(req.jd_text.strip()) < 10:
        raise HTTPException(400, "Paste a longer job description before generating a test.")

    test_id = uuid.uuid4().hex[:8]
    test_obj = copy.deepcopy(TEST_DATA)
    test_obj["test_id"] = test_id
    test_obj["role_title"] = (req.role_title or TEST_DATA.get("role") or "Cybersecurity Role").strip()
    test_obj["generated_from_jd_excerpt"] = req.jd_text.strip()[:240]
    test_obj["created_at"] = datetime.datetime.utcnow().isoformat() + "Z"

    TESTS[test_id] = test_obj
    return public_test_view(test_obj)


@app.get("/api/tests/{test_id}")
def get_test(test_id: str):
    test_obj = TESTS.get(test_id)
    if not test_obj:
        raise HTTPException(404, "Test not found. Ask the recruiter to generate a new test link.")
    return public_test_view(test_obj)


@app.post("/api/tests/{test_id}/submit")
def submit_test(test_id: str, req: SubmitRequest):
    test_obj = TESTS.get(test_id)
    if not test_obj:
        raise HTTPException(404, "Test not found. It may have expired — ask for a new link.")

    domain_stats: Dict[str, dict] = {}
    for q in test_obj["questions"]:
        domain = q["domain"]
        stats = domain_stats.setdefault(domain, {"correct": 0.0, "total": 0, "graded_type": q["type"]})
        given = req.answers.get(q["id"])
        if q["type"] == "mcq":
            stats["correct"] += 1.0 if grade_mcq(q, given) else 0.0
        else:
            stats["correct"] += grade_short_answer(q, given)
        stats["total"] += 1

    domain_breakdown = []
    mcq_correct_sum, mcq_total_sum = 0.0, 0
    for domain, stats in domain_stats.items():
        pct = round((stats["correct"] / stats["total"]) * 100) if stats["total"] else 0
        entry = {
            "domain": domain,
            "score_percent": pct,
            "questions_total": stats["total"],
            "graded_type": stats["graded_type"],
        }
        lab = DOMAIN_LAB_MAP.get(domain)
        if lab and pct < LAB_SCORE_THRESHOLD:
            entry["recommended_lab"] = lab
        domain_breakdown.append(entry)
        if stats["graded_type"] == "mcq":
            mcq_correct_sum += stats["correct"]
            mcq_total_sum += stats["total"]

    domain_breakdown.sort(key=lambda d: d["score_percent"])
    overall_score = round((mcq_correct_sum / mcq_total_sum) * 100) if mcq_total_sum else 0

    integ = req.integrity
    penalty = min(100, integ.tab_switch_count * 8 + integ.paste_count * 12 + integ.copy_attempt_count * 5)
    integrity_score = max(0, 100 - penalty)

    if integrity_score >= 90:
        integrity_level = "Clean"
    elif integrity_score >= 65:
        integrity_level = "Minor Flags"
    else:
        integrity_level = "High Risk"

    warnings = []
    if integ.tab_switch_count > 0:
        warnings.append(f"Candidate switched away from the test tab {integ.tab_switch_count} time(s).")
    if integ.paste_count > 0:
        warnings.append(f"Paste detected {integ.paste_count} time(s) in free-text answers.")
    if integ.copy_attempt_count > 0:
        warnings.append(f"Attempted to copy question content {integ.copy_attempt_count} time(s).")
    if integ.auto_submitted:
        warnings.append("Test was auto-submitted after the 30-minute timer expired.")
    if not warnings:
        warnings.append("No integrity flags raised during this session.")

    if overall_score >= 75 and integrity_score >= 80:
        verdict = "Strong Hire Signal"
    elif overall_score >= 55 and integrity_score >= 60:
        verdict = "Proceed to Interview"
    elif integrity_score < 50:
        verdict = "Integrity Review Required"
    else:
        verdict = "Needs Further Screening"

    return {
        "test_id": test_id,
        "candidate_name": req.candidate_name,
        "role_title": test_obj["role_title"],
        "overall_score": overall_score,
        "integrity_score": integrity_score,
        "integrity_level": integrity_level,
        "verdict": verdict,
        "time_taken_seconds": integ.time_taken_seconds,
        "domain_breakdown": domain_breakdown,
        "integrity_warnings": warnings,
        "integrity_raw": integ.model_dump(),
    }


@app.get("/api/demo-grade")
def demo_grade():
    """Static sample report (mock_grade.json) — lets the recruiter preview
    the results dashboard without a candidate completing a live test."""
    return GRADE_TEMPLATE
