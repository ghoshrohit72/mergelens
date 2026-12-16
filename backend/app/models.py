from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, model_validator

SHA = r"^[0-9a-f]{40}$"

class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=100)
    required: bool = True
    max_age_hours: int = Field(default=24, ge=1, le=720)

class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job: str = Field(min_length=1, max_length=100)
    commit: str = Field(pattern=SHA)
    status: Literal["success", "failed", "pending", "skipped"]
    collected_at: AwareDatetime
    pipeline_id: int = Field(ge=1)
    job_id: int = Field(ge=1)
    url: str | None = Field(default=None, max_length=1000)
    run_attempt: int | None = Field(default=None, ge=1)

class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project: str = Field(min_length=1, max_length=255)
    ref: str = Field(min_length=1, max_length=255)
    target_commit: str = Field(pattern=SHA)
    source: Literal["synthetic", "gitlab", "github", "manual"] = "manual"
    workflow: str | None = Field(default=None, max_length=100)
    rules: list[Rule] = Field(min_length=1, max_length=50)
    evidence: list[Evidence] = Field(max_length=2000)

    @model_validator(mode="after")
    def validate_rules(self):
        jobs = [rule.job for rule in self.rules]
        if len(jobs) != len(set(jobs)):
            raise ValueError("Each policy job must be unique")
        if not any(rule.required for rule in self.rules):
            raise ValueError("At least one required check is necessary")
        return self
