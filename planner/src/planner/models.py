"""Data models for Task Planner Agent."""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator
from datetime import datetime

# Canonical priority values
PRIORITIES_CANON = ("high", "medium", "low")

# Priority aliases mapping to canonical values
PRIORITIES_ALIASES = {
    "p1": "high",
    "p2": "medium",
    "p3": "low",
    "1": "high",
    "2": "medium",
    "3": "low",
    "urgent": "high",
    "normal": "medium",
    "high": "high",
    "medium": "medium",
    "low": "low"
}

# Canonical risk values
RISKS_CANON = ("high", "medium", "low")


class File(BaseModel):
    """File action in a step."""
    path: str
    action: str = Field(..., pattern="^(create|update|delete|refactor|migrate|verify|run_command)$")


class Validation(BaseModel):
    """Validation criteria for a step."""
    criteria: List[str] = Field(default_factory=list)
    tests: List[str] = Field(default_factory=list)


class Step(BaseModel):
    """Implementation step in migration plan."""
    id: str
    phase: str
    title: str
    description: str = ""
    priority: str
    type: str = ""
    estimatedTime: str = ""
    risk: Optional[str] = None
    category: Optional[str] = None
    action: Optional[str] = None
    dependencies: List[str] = Field(default_factory=list)
    files: List[File] = Field(default_factory=list)
    commands: List[str] = Field(default_factory=list)
    validation: Optional[Validation] = None

    @field_validator('priority', mode='before')
    @classmethod
    def normalize_priority(cls, v: Any) -> str:
        """Normalize priority to canonical values (high|medium|low)."""
        if v is None:
            return "medium"  # default

        # Lowercase and strip
        normalized = str(v).lower().strip()

        # Map via aliases
        canonical = PRIORITIES_ALIASES.get(normalized)

        if canonical and canonical in PRIORITIES_CANON:
            return canonical

        # If not in aliases or canon, default to medium
        return "medium"

    @field_validator('risk', mode='before')
    @classmethod
    def normalize_risk(cls, v: Any) -> Optional[str]:
        """Normalize risk to canonical values (high|medium|low) or None."""
        if v is None:
            return None

        # Lowercase and strip
        normalized = str(v).lower().strip()

        # Accept only canonical values
        if normalized in RISKS_CANON:
            return normalized

        # Invalid risk value, return None
        return None


class Feature(BaseModel):
    """Feature being migrated."""
    name: str
    route: str
    description: str = ""
    complexity: str = Field(default="medium", pattern="^(low|medium|high)$")
    estimatedEffort: str = ""


class Meta(BaseModel):
    """Plan metadata."""
    jobId: str
    taskId: str
    generatedAt: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    analysisJobId: Optional[str] = None
    generator: str = "task-planner-agent"
    version: str = "1.0.0"


class Packages(BaseModel):
    """Package dependencies."""
    composer: List[str] = Field(default_factory=list)
    npm: List[str] = Field(default_factory=list)


class Dependencies(BaseModel):
    """External dependencies."""
    packages: Packages = Field(default_factory=Packages)
    services: List[str] = Field(default_factory=list)
    external_apis: List[str] = Field(default_factory=list)


class Risk(BaseModel):
    """Risk item."""
    severity: str = Field(..., pattern="^(low|medium|high|critical)$")
    description: str
    mitigation: str = ""


class Testing(BaseModel):
    """Testing strategy."""
    unit_tests: List[str] = Field(default_factory=list)
    integration_tests: List[str] = Field(default_factory=list)
    e2e_tests: List[str] = Field(default_factory=list)


class Plan(BaseModel):
    """Complete migration plan."""
    meta: Meta
    feature: Feature
    steps: List[Step] = Field(min_items=1)
    dependencies: Dependencies = Field(default_factory=Dependencies)
    risks: List[Risk] = Field(default_factory=list)
    testing: Testing = Field(default_factory=Testing)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return self.model_dump(exclude_none=False)
