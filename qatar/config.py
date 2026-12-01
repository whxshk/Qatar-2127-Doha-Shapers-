"""Validated experiment and policy inputs."""
from math import isclose
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .assumptions import Assumptions
from .objectives import FAMILIES, KEYS, lift_weights, normalise

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
START = 2026
OBJECTIVES = FAMILIES
MINISTERS = ("economist", "environmentalist", "technologist", "humanist", "generalist", "custom")


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    years: int = Field(100, ge=1, le=100)
    ministers: tuple[str, ...] = MINISTERS[:4]
    seed: int = Field(42, ge=0, le=2**32 - 1)
    mode: Literal["sandbox", "ai"] = "sandbox"
    utility_model: Literal["adaptive_v2", "adaptive", "calibrated", "legacy"] = "adaptive_v2"
    scenario: Literal["optimistic", "moderate", "adverse"] = "moderate"
    budget: float = Field(28, ge=0, le=120)  # constant 2026 QAR billion
    population_growth: float = Field(.009, ge=-.02, le=.035)
    transition: float = Field(.013, ge=0, le=.055)
    frequency: Literal[1, 5, 10] = 1
    repeats: int = Field(1, ge=1, le=20)
    custom_weights: tuple[float, float, float, float] = (.25, .25, .25, .25)

    policy_weights: tuple[Annotated[float, Field(ge=0, le=100)], ...] | None = None
    assumptions: Assumptions = Field(default_factory=Assumptions)
    minister_name: str = Field("Custom", min_length=1, max_length=40)

    @field_validator("policy_weights")
    @classmethod
    def validate_policy(cls, values):
        if values is None:
            return None
        if len(values) != len(KEYS):
            raise ValueError("Provide one weight for each of the 20 priorities.")
        return normalise(values)

    @field_validator("ministers")
    @classmethod
    def valid_ministers(cls, value):
        if not value or len(set(value)) != len(value) or set(value) - set(MINISTERS):
            raise ValueError("Choose distinct ministers from the six supported profiles.")
        return value

    @field_validator("custom_weights")
    @classmethod
    def normalize(cls, value):
        total = sum(value)
        if min(value) < 0 or not total or total == float("inf"):
            raise ValueError("Use finite, nonnegative weights with a positive sum.")
        if isclose(total, 1., rel_tol=0., abs_tol=1e-12):
            return value
        return tuple(weight / total for weight in value)


def weights_for(minister, config):
    if minister == "custom":
        return config.custom_weights
    if minister == "generalist":
        return (.25,) * 4
    return tuple(.55 if index == MINISTERS.index(minister) else .15 for index in range(4))


def policy_weights_for(minister, config):
    if minister == "generalist":
        return (1 / len(KEYS),) * len(KEYS)
    if minister == "custom" and config.policy_weights is not None:
        return config.policy_weights
    return lift_weights(weights_for(minister, config))


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(min_length=1, max_length=80)
    cell: str = Field(pattern=r"^Q-\d{5}$")
    scale: int = Field(1, ge=1, le=3, strict=True)
    start_in: int = Field(0, ge=0, le=10, strict=True)
    rationale: str = Field(min_length=1, max_length=500)
    analogue: str | None = Field(default=None, max_length=80)
    novel_title: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def novel_analogue(self):
        if self.project == "novel" and not self.novel_title:
            raise ValueError("Novel proposals require a title.")
        if self.project != "novel" and (self.analogue or self.novel_title):
            raise ValueError("Only novel proposals can specify an analogue and title.")
        return self


class Agenda(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decisions: list[Decision] = Field(max_length=12)
