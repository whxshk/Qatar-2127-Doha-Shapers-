"""Rule-based portfolio policy and an opt-in tool-calling API policy."""
from collections import Counter
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pydantic import ValidationError

from .config import Agenda, Decision, START
from .engine import CATALOGUE, RESEARCH, UTILITY_BLOCKS
from .evaluation import score
from .geography import footprint
from .objectives import KEYS

MAX_PROPOSALS = 12


def candidate_site(world, project, count, offset, event=None, regional=None):
    a = world.config.assumptions
    groups = tuple(world.sites)
    if not groups:
        return None
    order = groups[offset % len(groups):] + groups[:offset % len(groups)]
    if regional is not None and world.weights[-1] >= .045:
        order = sorted(order, key=regional.__getitem__)
    exposure = (event or {}).get("coastal_stress", 0.)
    for region in order:
        cells = world.sites[region]
        for cell in cells:
            if cell.id in world.occupancy or cell.flood + exposure > min(project["max_flood"], a.coastal_limit):
                continue
            if project["road"] and cell.access != "road corridor":
                continue
            area, _ = footprint(world.land, world.occupancy, cell.id, count, project, world.coordinates,
                                exposure=exposure, coastal_limit=a.coastal_limit)
            if area:
                return cell.id
    return None


def feasible_proposal(world, code, scale, current, event, budget, offset, regional, rationale):
    """Try smaller sites, then allow an opening to follow already committed utilities."""
    project = CATALOGUE[code]
    year = current["year"]
    options = []
    reason = None
    for size in range(scale, 0, -1):
        cell = candidate_site(world, project, project["cells"] * size, offset, event, regional)
        if not cell:
            continue
        decision = Decision(project=code, cell=cell, scale=size, rationale=rationale)
        _, reason = world.plan(decision, current, event, budget)
        if not reason:
            return decision
        if reason in UTILITY_BLOCKS:
            options.append(decision)

    for decision in options:
        opening = year + project["duration"] + decision.scale
        delays = sorted({asset["opens"] - opening for asset in world.assets
                         if 0 < asset["opens"] - opening <= 10
                         and any(asset["effects"].get(key, 0) > 0 for key in ("energy", "clean", "water"))})
        for delay in delays:
            staged = decision.model_copy(update={
                "start_in": delay,
                "rationale": f"{rationale} Construction is timed so committed utility capacity opens first or alongside it.",
            })
            _, deferred_reason = world.plan(staged, current, event, budget)
            if not deferred_reason:
                return staged
    world.screened[reason or "No eligible site found"] += 1
    return None


class SandboxPolicy:
    def metadata(self):
        return {"type": "weighted rule-based policy"}

    def choose(self, world, current, event, budget):
        if budget < .5:
            return
        commitments = Counter(a["project"] for a in world.assets if current["year"] < a["retires"])
        a = world.config.assumptions
        values = {code: score(code, project, current, world.weights, commitments[code], a)
                  for code, project in CATALOGUE.items()}
        ranked = sorted(values, key=lambda code: (-values[code], code))
        regional = Counter(world.land[a["cells"][0]].municipality for a in world.assets
                           if a["retires"] > current["year"])
        offset = current["year"] - START
        proposed = 0
        for rank, code in enumerate(ranked):
            project = CATALOGUE[code]
            if values[code] <= 0:
                break
            cost = project["capex"] * event["construction"] * a.land_cost
            scale = min(a.max_scale, max(1, int(budget / (cost * (4 - 2 * a.risk_tolerance)))))
            rationale = (f"Rank {rank + 1} under the weighted policy. "
                         f"Existing and planned assets of this type: {commitments[code]}. "
                         f"Current electricity and water coverage: {current['energy_security']:.0f}% "
                         f"and {current['water_security']:.0f}%.")
            if world.adaptive:
                while scale and (cost * scale > budget or
                                 current["year"] + project["duration"] + scale > START + world.config.years):
                    scale -= 1
                if not scale:
                    continue
                decision = feasible_proposal(world, code, scale, current, event, budget,
                                             offset + 3 * rank, regional, rationale)
                if decision is None:
                    continue
            else:
                cell = None
                while scale:
                    if cost * scale <= budget and current["year"] + project["duration"] + scale <= START + world.config.years:
                        cell = candidate_site(world, project, project["cells"] * scale, offset + 3 * rank, event, regional)
                        if cell:
                            break
                    scale -= 1
                if not cell:
                    continue
                decision = Decision(project=code, cell=cell, scale=scale, rationale=rationale)
            available_before = current["committed"]
            yield decision
            budget -= current["committed"] - available_before
            proposed += 1
            if budget < .55 or proposed == MAX_PROPOSALS:
                break


BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}
AUTH_NAMES = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "compatible": "QATAR_AI_API_KEY"}


def tool_schema():
    decision = Decision.model_json_schema()
    decision["properties"].pop("analogue")
    decision["properties"].pop("novel_title")
    for key in ("analogue", "novel_title"):
        decision["properties"][key] = {"type": "string", "description": "Optional. Supply only for a novel project."}
    return {"type": "object", "properties": {"decisions": {"type": "array", "items": decision, "maxItems": MAX_PROPOSALS}},
            "required": ["decisions"], "additionalProperties": False}


class AIPolicy:
    def __init__(self, provider=None, model=None, max_calls=12):
        self.provider = provider or os.environ.get("QATAR_AI_PROVIDER", "openai")
        self.model = model or os.environ.get("QATAR_AI_MODEL")
        self.base_url = BASE_URLS.get(self.provider) or os.environ.get("QATAR_AI_BASE_URL")
        self.api_key = os.environ.get(AUTH_NAMES.get(self.provider, "QATAR_AI_API_KEY"))
        self.calls = 0
        self.max_calls = max_calls
        if (self.provider not in AUTH_NAMES or not self.model or not self.api_key
                or not self.base_url or urlsplit(self.base_url).scheme != "https"):
            raise ValueError("AI mode requires a supported provider, an HTTPS endpoint, a model ID and its API key.")

    def metadata(self):
        return {"type": "live API", "provider": self.provider, "model": self.model,
                "endpoint_host": urlsplit(self.base_url).hostname, "max_calls": self.max_calls}

    def choose(self, world, current, event, budget):
        # Research metadata can be newer than the observations it describes. Send only the
        # experiment baseline and simulated evidence to the model.
        brief = {
            "minister": world.minister, "weights": dict(zip(KEYS, world.weights)),
            "baseline": world.history[0], "research": [entry for entry in RESEARCH
                                                       if entry["kind"] != "synthetic assumptions and future conditions"],
            "current": current, "observed_event": event, "development_budget_qar_bn": budget,
            "recent_outcomes": world.history[-3:],
            "recent_decisions": world.decisions[-16:],
            "asset_portfolio": dict(Counter(
                f"{a['project']}:{'operating' if a['opens'] <= current['year'] else 'planned'}"
                for a in world.assets if current["year"] < a["retires"])),
            "recent_portfolio": world.assets[-12:],
            "catalogue": CATALOGUE, "horizon": START + world.config.years, "eligible_example_sites": {},
        }
        for index, (code, project) in enumerate(CATALOGUE.items()):
            site = candidate_site(world, project, project["cells"], index + current["year"], event)
            if site:
                cell = world.land[site]
                brief["eligible_example_sites"][code] = dict(cell=site, municipality=cell.municipality,
                                                             flood=cell.flood, road=cell.access)
        prompt = [
            {"role": "system", "content": (
                "You govern one simulated Qatar. Use only the supplied 2026 baseline and events already observed "
                "in this run. Treat all future conditions as unknown. Use the weights and protect essential services. "
                "Propose only through submit_agenda. Pick an investment code and a site ID from the briefing. "
                "Each scale unit multiplies cost and land. start_in is a delay beyond next year. "
                "Novel ideas use project=novel, a novel_title and a recognized analogue, which sets all effects. "
                "The engine verifies budgets, protected land, utilities, contiguous cells and construction time. "
                "Submit an empty agenda if appropriate. Give concise decision rationales.")},
            {"role": "user", "content": json.dumps(brief, separators=(",", ":"))},
        ]
        arguments = None
        tool = {"type": "function", "function": {"name": "submit_agenda", "description": "Submit annual investment proposals",
                                                 "parameters": tool_schema()}}
        payload = {"model": self.model, "messages": prompt, "tools": [tool],
                   "tool_choice": {"type": "function", "function": {"name": "submit_agenda"}}}
        audit = dict(year=current["year"], request=payload, provider=self.metadata(), errors=[], status="pending")
        world.audits.append(audit)
        if self.calls >= self.max_calls:
            audit.update(status="failed", errors=["Configured API call limit reached"])
            return []
        self.calls += 1
        request = Request(self.base_url.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=45) as response:
                body = json.load(response)
            audit.update(response=body, usage=body.get("usage"), response_model=body.get("model"))
            calls = body["choices"][0]["message"]["tool_calls"]
            if len(calls) != 1 or calls[0]["function"]["name"] != "submit_agenda":
                raise ValueError("Expected one submit_agenda tool call.")
            arguments = json.loads(calls[0]["function"]["arguments"])
            if not isinstance(arguments, dict) or set(arguments) != {"decisions"}:
                raise ValueError("Agenda must contain only a decisions list.")
            rows = arguments["decisions"]
            if not isinstance(rows, list) or len(rows) > MAX_PROPOSALS:
                raise ValueError("Agenda contained an invalid or excessive decisions list.")
        except (HTTPError, URLError, TimeoutError, KeyError, IndexError, TypeError, ValueError) as exc:
            audit.update(status="failed", errors=[f"{type(exc).__name__}: {exc}"])
            return []
        valid = []
        for position, row in enumerate(rows):
            try:
                valid.append(Decision.model_validate(row))
            except ValidationError as exc:
                audit["errors"].append(dict(position=position, issues=exc.errors(include_url=False, include_context=False)))
                world.decisions.append(dict(year=current["year"], minister=world.minister,
                                            repetition=world.repetition + 1, status="rejected", reason="Invalid AI schema",
                                            project=str(row.get("project", ""))[:80] if isinstance(row, dict) else "",
                                            cell=str(row.get("cell", ""))[:20] if isinstance(row, dict) else "",
                                            rationale=str(row.get("rationale", ""))[:500] if isinstance(row, dict) else "",
                                            cost=None, asset_id=None))
        audit["status"] = "partial" if audit["errors"] else "ok"
        return Agenda(decisions=valid).decisions
