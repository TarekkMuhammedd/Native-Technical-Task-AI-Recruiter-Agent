from enum import Enum
from pydantic import BaseModel, Field


class Status(str, Enum):
    FOUND = "found"
    INVITED = "invited"
    CONNECTED = "connected"
    MESSAGED = "messaged"
    FOLLOWED_UP = "followed_up"
    REPLIED = "replied"
    APPLIED = "applied"
    NOT_INTERESTED = "not_interested"
    NO_RESPONSE = "no_response"


class ApplyMethod(str, Enum):
    WEBSITE = "website"
    EMAIL = "email"
    LINKEDIN_CHAT = "linkedin_chat"


class RoleStatus(str, Enum):
    OPEN = "open"
    FILLED = "filled"
    ON_HOLD = "on_hold"


class LinkedInProfile(BaseModel):
    id: str
    name: str
    headline: str
    current_title: str
    current_company: str
    years_experience: int
    location: str
    education: str
    skills: list[str]
    certifications: list[str]
    notable_detail: str  # specific thing used to personalize messages
    detail_hook: str = ""   # short phrase from the profile for the connection note


class SearchProfile(BaseModel):
    titles: list[str]
    skills: list[str]
    min_years: int
    max_years: int
    location: str
    must_haves: list[str]
    nice_to_haves: list[str]
    boolean_queries: list[str]


class ScoreResult(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: str  # one line
    meets_must_haves: bool


class RoleConfig(BaseModel):
    role_id: str
    title: str
    client_name: str
    client_confidential: bool = True
    jd_text: str
    must_haves: list[str]
    nice_to_haves: list[str]
    target_companies: list[str] = []
    exclusions: list[str] = []
    target_count: int = 40
    apply_method: ApplyMethod = ApplyMethod.WEBSITE
    apply_value: str = ""  # link or email
    language: str = "en"
    min_years: int = 0
    max_years: int = 99
    locations: list[str] = []
    degree_keyword: str = ""
    title_keywords: list[str] = []
    title_ar: str = ""
    role_summary: str = ""
    role_summary_ar: str = ""
    sender_name: str = ""
    faq: dict[str, str] = {}
    faq_ar: dict[str, str] = {}
    status: RoleStatus = RoleStatus.OPEN
    