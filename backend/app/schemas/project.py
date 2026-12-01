from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProjectCreateRequest(BaseModel):
    """Payload for creating a new project."""

    name: str = Field(min_length=1, max_length=150)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name must not be blank")
        return cleaned


class ProjectUpdateRequest(BaseModel):
    """Payload for updating an existing project."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Project name must not be blank")
        return cleaned

    @model_validator(mode="after")
    def reject_explicit_null_name(self) -> "ProjectUpdateRequest":
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Project name cannot be null")
        return self


class ProjectMemberAddRequest(BaseModel):
    """Payload for adding a member to a project."""

    user_id: int = Field(gt=0)


class ProjectMemberResponse(BaseModel):
    """Project member summary."""

    id: int
    user_id: int
    name: str
    email: str
    joined_at: datetime


class ProjectResponse(BaseModel):
    """Project summary response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    owner_id: int
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(ProjectResponse):
    """Detailed project response including project members."""

    members: list[ProjectMemberResponse] = []
