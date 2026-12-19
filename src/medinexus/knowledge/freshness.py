"""Source-specific review and content freshness requirements."""

from pydantic import BaseModel, ConfigDict, Field


class SourceFreshnessPolicy(BaseModel):
    """Set separate limits for governance review and acquired content age.

    These durations describe requirements. Review evidence and content accuracy
    must be established separately.
    """

    model_config = ConfigDict(
        extra="forbid", frozen=True, revalidate_instances="always"
    )

    review_interval_seconds: int = Field(strict=True, gt=0)
    max_content_age_seconds: int = Field(strict=True, gt=0)
