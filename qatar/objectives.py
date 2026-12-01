"""The policy dimensions, published proxies and preset weight mappings."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Objective:
    id: str
    label: str
    family: str
    measure: str


GROUPS = {
    "Economic development": (
        Objective("growth", "Economic growth", "economy", "Incremental real output after its diversification and enterprise portions"),
        Objective("diversify", "Economic diversification", "economy", "Growth outside petrochemicals and logistics concentration"),
        Objective("fiscal", "Fiscal sustainability", "economy", "Conservative tax yield net of project maintenance and capital recovery"),
        Objective("enterprise", "Entrepreneurship and private-sector development", "economy", "Business, tourism and industry jobs proxy"),
    ),
    "Human development": (
        Objective("health", "Healthcare", "wellbeing", "Added healthcare capacity"),
        Objective("education", "Education and human capital", "wellbeing", "Added education capacity"),
        Objective("housing", "Housing affordability", "wellbeing", "Housing capacity and affordability-designated housing investments"),
        Objective("equity", "Social wellbeing and equitable access", "wellbeing", "Equity effects outside the housing, mobility and culture proxies"),
    ),
    "Environment & climate": (
        Objective("biodiversity", "Biodiversity and conservation", "environment", "Habitat effects and restoration of protected land"),
        Objective("emissions", "Carbon emissions reduction", "environment", "Conventional electricity displaced by incremental renewables, net of electricity demand"),
        Objective("adaptation", "Climate adaptation and resilience", "environment", "Project resilience effects"),
    ),
    "Resource security": (
        Objective("water", "Water security", "environment", "Net potable and recycled water capacity"),
        Objective("food", "Food security", "wellbeing", "Domestic food capacity"),
        Objective("energy", "Energy independence and reliability", "environment", "Firm supply plus part of renewable output, net of demand"),
    ),
    "Innovation": (
        Objective("research", "Research and development", "innovation", "Research-designated portion of innovation capacity"),
        Objective("technology", "Technological advancement", "innovation", "Technology deployment portion of innovation capacity"),
    ),
    "Land & society": (
        Objective("mobility", "Public transportation and mobility", "wellbeing", "Residents served by incremental transport capacity"),
        Objective("heritage", "Cultural heritage and national identity", "wellbeing", "Arts, libraries and museums as a proxy for cultural provision"),
        Objective("livability", "Urban livability and community spaces", "wellbeing", "Community and public-realm equity benefits"),
        Objective("regional", "Balanced regional development", "wellbeing", "Land footprint outside the most invested municipalities"),
    ),
}
OBJECTIVES = tuple(item for group in GROUPS.values() for item in group)
KEYS = tuple(item.id for item in OBJECTIVES)
FAMILIES = ("economy", "environment", "innovation", "wellbeing")
SIMPLE = (
    ("Economic prosperity", ("growth", "diversify", "fiscal", "enterprise")),
    ("Nature and climate", ("biodiversity", "emissions", "adaptation")),
    ("Technology and innovation", ("research", "technology")),
    ("Health and happiness", ("health", "equity", "livability")),
    ("Education", ("education",)),
    ("Food and water security", ("food", "water", "energy")),
    ("Culture and heritage", ("heritage",)),
    ("Housing and transportation", ("housing", "mobility", "regional")),
)


def normalise(values):
    total = sum(values)
    if not total:
        return (1 / len(values),) * len(values)
    if abs(total - 1) < 1e-12:
        return tuple(values)
    return tuple(value / total for value in values)


def lift_weights(weights):
    counts = {family: sum(item.family == family for item in OBJECTIVES) for family in FAMILIES}
    return tuple(weights[FAMILIES.index(item.family)] / counts[item.family] for item in OBJECTIVES)


def simple_weights(weights):
    mapped = {key: value / len(keys) for (_, keys), value in zip(SIMPLE, weights) for key in keys}
    return normalise(tuple(mapped[key] for key in KEYS))
