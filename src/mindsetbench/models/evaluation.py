from typing import Literal

from pydantic import BaseModel, ConfigDict


class ArtifactEvaluation(BaseModel):
    """Versioned, allowlisted semantic grader; never an executable model-supplied path."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal[
        "cascade-plan",
        "conservation-policy",
        "causal-witness",
        "allocation-certificate",
        "archive-inquiry",
        "performative-policy",
        "transfer-plan",
    ]
    variant: Literal["base", "frontier"]
    version: Literal["1"] = "1"
