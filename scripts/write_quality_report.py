from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pointerflow.motion import PROFILES, generate_human_path
from pointerflow.motion_quality import analyze_path_quality, summarize_quality_metrics

FIXTURE_PATH = PROJECT_ROOT / "fixtures" / "path_cases.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "checks" / "motion_quality.json"
SEED_SWEEP_START = (120.0, 400.0)
SEED_SWEEP_TARGET = (900.0, 240.0)
SEED_SWEEP_BOUNDS = (0.0, 0.0, 1440.0, 900.0)
SEED_SWEEP_SEEDS = tuple(range(20))
TIMING_TARGETS = {
    "short": (0.120, 0.350),
    "medium": (0.350, 0.900),
    "long": (0.900, 1.800),
}


def main() -> int:
    report = build_quality_report()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(REPORT_PATH)
    return 0 if report["ok"] else 1


def build_quality_report() -> dict[str, object]:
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
        "seed_statistics": _seed_statistics(),
    }
    return report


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


def _seed_statistics() -> dict[str, object]:
    profiles = {}
    for profile_name in sorted(PROFILES):
        qualities = []
        for seed in SEED_SWEEP_SEEDS:
            path = generate_human_path(
                start=SEED_SWEEP_START,
                end=SEED_SWEEP_TARGET,
                bounds=SEED_SWEEP_BOUNDS,
                profile=profile_name,
                seed=seed,
            )
            qualities.append(
                analyze_path_quality(
                    path,
                    expected_start=SEED_SWEEP_START,
                    expected_end=SEED_SWEEP_TARGET,
                )
            )

        profiles[profile_name] = {
            "path_count": len(qualities),
            "metrics": summarize_quality_metrics(qualities),
        }

    return {
        "start": list(SEED_SWEEP_START),
        "target": list(SEED_SWEEP_TARGET),
        "bounds": list(SEED_SWEEP_BOUNDS),
        "seeds": list(SEED_SWEEP_SEEDS),
        "profiles": profiles,
    }


if __name__ == "__main__":
    raise SystemExit(main())
