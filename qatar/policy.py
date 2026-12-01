"""Rule-based portfolio policy and an opt-in tool-calling API policy."""
from collections import Counter
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pydantic import ValidationError

from .config import Agenda, Decision, OBJECTIVES, START
from .engine import CATALOGUE, RESEARCH
from .geography import footprint

MAX_PROPOSALS = 12


def score(project, current, weights, concentration):
    e = project["effects"]
    water = e.get("water", 0) + e.get("recycling", 0)
    power = e.get("energy", 0) + e.get("clean", 0)
    environment = 1.05 * e.get("habitat", 0) + .36 * e.get("clean", 0) + .028 * e.get("recycling", 0)
    economy = .68 * e.get("gdp", 0) + 17 * e.get("jobs", 0)
    innovation = .85 * e.get("innovation", 0)
    wellbeing = (.54 * e.get("equity", 0) + 8.0 * e.get("housing", 0) + 7 * e.get("health", 0)
                 + 6.1 * e.get("education", 0) + 3.2 * e.get("transport", 0)
                 + 4.5 * e.get("food", 0) + .19 * e.get("resilience", 0))
    weighted = sum(x * y for x, y in zip((economy, environment, innovation, wellbeing), weights))
    # Shared service and resilience incentives grow when coverage is tight.
    service = max(0, 120 - current["energy_security"]) * .034 * (power - project["energy_load"])
    service += max(0, 120 - current["water_security"]) * .0024 * (water - project["water_load"])
    for key, coefficient in (("housing", 1.8), ("health", 1.5), ("education", 1.3), ("transport", .9)):
        coverage = current[key] / current["population"]
        service += max(0, 1.23 - coverage) * coefficient * e.get(key, 0)
    return ((weighted + service) / ((project["capex"] + 3 * project["opex"]) ** .58)
            / (1 + .22 * concentration) / (1 + .045 * project["duration"]))


def candidate_site(world, project, count, offset):
    groups = tuple(world.sites.values())
    for i in range(len(groups)):
        cells = groups[(i + offset) % len(groups)]
        for cell in cells:
            if cell.id in world.occupancy or cell.flood > project["max_flood"]:
                continue
            if project["road"] and cell.access != "road corridor":
                continue
            area, _ = footprint(world.land, world.occupancy, cell.id, count, project, world.coordinates)
            if area:
                return cell.id
    return None


class SandboxPolicy:
    def metadata(self):
        return {"type": "weighted rule-based policy"}

    def choose(self, world, current, event, budget):
        if budget < .5:
            return
        commitments = Counter(a["project"] for a in world.assets if current["year"] < a["retires"])
        ranked = sorted(CATALOGUE, key=lambda code: (-score(CATALOGUE[code], current, world.weights,
                                                          commitments[code]), code))
        offset = current["year"] - START
        proposed = 0
        for rank, code in enumerate(ranked):
            project = CATALOGUE[code]
            if score(project, current, world.weights, commitments[code]) <= 0:
                break
            scale = min(3, max(1, int(budget / (project["capex"] * event["construction"] * 3))))
            if project["capex"] * scale * event["construction"] > budget:
                continue
            if current["year"] + project["duration"] + scale > START + world.config.years:
                continue
            cell = candidate_site(world, project, project["cells"] * scale, offset + 3 * rank)
            if not cell:
                continue
            available_before = current["committed"]
            yield Decision(project=code, cell=cell, scale=scale,
                           rationale=(f"Rank {rank + 1} under the weighted policy. "
                                      f"Existing and planned assets of this type: {commitments[code]}. "
                                      f"Current electricity and water coverage: {current['energy_security']:.0f}% "
                                      f"and {current['water_security']:.0f}%."))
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
            "minister": world.minister, "weights": dict(zip(OBJECTIVES, world.weights)),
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
            site = candidate_site(world, project, project["cells"], index + current["year"])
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
