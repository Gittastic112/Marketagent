"""Run from the backend Python environment: python -m app.services.brief_evaluation."""

import json

from app.services.brief_evaluation.suite import run_offline_suite, suite_basis

if __name__ == "__main__":
    print(json.dumps(run_offline_suite(suite_basis()["suite_sha256"]), indent=2, ensure_ascii=False))
