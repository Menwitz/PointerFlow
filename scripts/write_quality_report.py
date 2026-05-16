from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pointerflow.motion import generate_human_path
from pointerflow.motion_quality import analyze_path_quality

FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "path_cases.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "checks" / "motion_quality.json"
TIMING_TARGETS = {
    "short": (0.120, 0.350),
    "medium": (0.350, 0.900),
    "long": (0.900, 1.800),
}


def main() -> int:
    fixtures = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    cases = []
    all_ok = True

    for fixture in fixtures:
        path = generate_human_path(
            start=tuple(fixture["start"]),
            end=tuple(fixture["target"]),
            bounds=tuple(fixture["bounds"]),
            profile=fixture["profile"],
            seed=fixture["seed"],
            overshoot_probability=0.0,
            hesitation_probability=0.0,
        )
        quality = analyze_path_quality(
            path,
            expected_start=tuple(fixture["start"]),
            expected_end=tuple(fixture["target"]),
        )
        checks = _case_checks(fixture["name"], quality)
        all_ok = all_ok and all(checks.values())
        cases.append(
            {
                "name": fixture["name"],
                "metrics": quality.as_dict(),
                "checks": checks,
            }
        )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ok": all_ok,
        "cases": cases,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(REPORT_PATH)
    return 0 if all_ok else 1


def _case_checks(case_name, quality):
    min_duration, max_duration = TIMING_TARGETS[case_name]
    return {
        "duration_target": min_duration <= quality.duration <= max_duration,
        "frame_pacing": 60.0 <= quality.sample_rate <= 120.0,
        "continuous_steps": quality.max_step_distance <= 40.0,
        "start_exact": quality.start_error == 0.0,
        "end_exact": quality.end_error == 0.0,
        "no_backward_vibration": quality.backward_steps == 0,
        "slow_start": quality.initial_speed_ratio <= 0.50,
        "slow_landing": quality.final_speed_ratio <= 0.50,
    }


if __name__ == "__main__":
    raise SystemExit(main())
