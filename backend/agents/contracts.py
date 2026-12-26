"""Validated local-intake data contracts."""
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool

MAX_FILE_BYTES = 65_536
FIELDS = ("data_gb", "validity_days", "price")


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message_id: str = Field(min_length=1, max_length=128)
    offer_id: str = Field(min_length=1, max_length=128)
    body: str = Field(min_length=1, max_length=8000)
    # Optional attestation supplied by a trusted intake adapter, not extracted
    # from the email's own From header. Never claim this authenticates mail.
    source_verified: StrictBool | None = None
    effective_at: AwareDatetime | None = None


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str
    value: str = Field(min_length=1, max_length=120)
    quote: str = Field(min_length=3, max_length=500)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[Fact] = Field(max_length=3)
