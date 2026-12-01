"""Run Qatar 2126 without Streamlit."""
import argparse
import json
import os
from pathlib import Path

from qatar.config import Config, MINISTERS, ROOT, START
from qatar.engine import MIN_LEAD, replay_settings, run_experiment
from qatar.policy import AIPolicy, SandboxPolicy
from qatar.results import save_outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--years", type=int)
    parser.add_argument("--minister", choices=(*MINISTERS, "all"), nargs="+")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--mode", choices=("sandbox", "ai"))
    parser.add_argument("--scenario", choices=("optimistic", "moderate", "adverse"))
    parser.add_argument("--budget", type=float)
    parser.add_argument("--population-growth", type=float)
    parser.add_argument("--transition", type=float)
    parser.add_argument("--frequency", type=int, choices=(1, 5, 10))
    parser.add_argument("--repeats", type=int)
    parser.add_argument("--weights", type=float, nargs=4)
    parser.add_argument("--max-ai-calls", type=int)
    parser.add_argument("--provider", choices=("openai", "gemini", "compatible"))
    parser.add_argument("--model")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    try:
        raw = json.loads(args.config.read_text()) if args.config else {}
        if "config" in raw:
            raw = replay_settings(raw["config"], raw.get("revision"))
        for key in ("years", "seed", "mode", "scenario", "budget", "population_growth", "transition", "frequency", "repeats"):
            if getattr(args, key) is not None:
                raw[key] = getattr(args, key)
        if args.minister:
            raw["ministers"] = MINISTERS[:4] if args.minister == ["all"] else args.minister
        if args.weights:
            raw["custom_weights"] = args.weights
        config = Config.model_validate(raw)
        if config.mode == "ai":
            max_calls = args.max_ai_calls
            if max_calls is None:
                max_calls = int(os.environ.get("QATAR_AI_MAX_CALLS", "12"))
            calls = len(range(START + 1, START + config.years - MIN_LEAD + 1, config.frequency)) * len(config.ministers) * config.repeats
            if max_calls < calls:
                raise ValueError(f"This run schedules {calls} API calls. Increase --max-ai-calls or reduce its scope.")
            policy = AIPolicy(args.provider, args.model, max_calls=max_calls)
        else:
            policy = SandboxPolicy()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    def progress(minister, repetition, state, decisions):
        if args.verbose or state["year"] % 10 == 0 or state["year"] == 2026 + config.years:
            print(f"{minister:17} repeat={repetition + 1:2d} year={state['year']} GDP={state['gdp']:8.1f} "
                  f"QAR bn   wellbeing={state['wellbeing']:5.1f}   decisions={len(decisions)}", flush=True)

    result = run_experiment(config, policy, progress)
    path = save_outputs(result, args.output)
    audits = [audit for run in result["runs"] for audit in run["ai_audit"]]
    failed = sum(audit["status"] == "failed" for audit in audits)
    print(f"Experiment {result['id']} saved to {path}")
    if audits:
        print(f"AI decisions: {failed} failed, {sum(a['status'] == 'partial' for a in audits)} partial, "
              f"{len(audits)} scheduled. Failures are recorded in the exported state.")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
