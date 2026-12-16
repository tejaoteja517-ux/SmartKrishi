from datetime import date
import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Lang = Literal["kn", "en"]
RecordType = Literal["price", "arrival", "auction", "notice"]
PriceUnit = Literal["Quintal", "Kg"]


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=6)
    full_name: str
    district: Optional[str] = None
    preferred_language: Lang = "kn"


class AdminRegisterIn(RegisterIn):
    registration_secret: str = Field(min_length=1)


class LoginIn(BaseModel):
    email: str
    password: str


class FarmerAccessIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    phone: str
    preferred_language: Lang = "kn"

    @field_validator("full_name", "district")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("must contain at least 2 characters")
        return value

    @field_validator("phone")
    @classmethod
    def normalize_indian_mobile(cls, value: str) -> str:
        normalized = re.fullmatch(r"(?:\+?91[\s-]?)?([6-9](?:[\s-]?\d){9})", value.strip())
        if not normalized:
            raise ValueError("Enter a valid 10-digit Indian mobile number")
        digits = normalized.group(1).replace(" ", "").replace("-", "")
        return f"+91{digits}"


class Profile(BaseModel):
    id: str
    full_name: Optional[str] = None
    district: Optional[str] = None
    preferred_language: Lang = "kn"
    role: Literal["farmer", "admin"] = "farmer"


class TokenOut(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    profile: Profile


# ----------------------------------------------------------------- query
class QueryIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    language: Optional[Lang] = None  # UI language; detected from text if omitted
    want_audio: bool = True


class SourceCitation(BaseModel):
    source_name: str
    source_url: Optional[str] = None
    record_date: date
    market: Optional[str] = None
    commodity: Optional[str] = None


class QueryOut(BaseModel):
    answered: bool
    answer: str
    language: Lang
    intent: str
    transcript: Optional[str] = None  # set for voice queries
    sources: list[SourceCitation] = []
    audio_base64: Optional[str] = None  # mp3
    reason: Optional[str] = None


# ----------------------------------------------------------------- admin
class RecordIn(BaseModel):
    record_type: RecordType
    commodity: Optional[str] = None
    market: Optional[str] = None
    district: Optional[str] = None
    variety: Optional[str] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    modal_price: Optional[float] = None
    price_unit: PriceUnit = "Quintal"
    arrival_qty: Optional[float] = None
    auction_time: Optional[str] = None
    title: Optional[str] = None
    body: Optional[str] = None  # free text for notices
    record_date: date
    source_name: str
    source_url: Optional[str] = None
    verified: bool = True

    @model_validator(mode="after")
    def validate_prices(self):
        if self.record_type == "price":
            if not self.commodity or not self.market:
                raise ValueError("commodity and market are required for price records")
            values = [v for v in (self.min_price, self.max_price, self.modal_price) if v is not None]
            if not values:
                raise ValueError("at least one price is required")
            if any(v <= 0 for v in values):
                raise ValueError("prices must be greater than zero")
            if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
                raise ValueError("minimum price cannot exceed maximum price")
            if self.modal_price is not None:
                if self.min_price is not None and self.modal_price < self.min_price:
                    raise ValueError("modal price cannot be below minimum price")
                if self.max_price is not None and self.modal_price > self.max_price:
                    raise ValueError("modal price cannot exceed maximum price")
        return self


class SourceIn(BaseModel):
    name: str
    url: Optional[str] = None
    kind: Literal["portal", "api", "notice", "manual"] = "portal"
    active: bool = True


class RoleIn(BaseModel):
    role: Literal["farmer", "admin"]


class SchemeIn(BaseModel):
    id: str
    level: Literal["central", "state"]
    state: Optional[str] = None
    category: Optional[str] = None
    name_en: str
    name_kn: Optional[str] = None
    aliases: list[str] = []
    department: Optional[str] = None
    summary: Optional[str] = None
    benefits: Optional[str] = None
    eligibility: Optional[str] = None
    how_to_apply: Optional[str] = None
    documents: Optional[str] = None
    helpline: Optional[str] = None
    official_url: Optional[str] = None
    source_name: str
    source_url: Optional[str] = None
    last_checked: date
    verified: bool = False
    review_notes: list[str] = []
