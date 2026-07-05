from pydantic import BaseModel, EmailStr
from datetime import datetime

class EmployeeOnboardRequest(BaseModel):
    name: str
    email: EmailStr
    designation: str

class EmployeeOnboardResponse(BaseModel):
    email: EmailStr
    password: str


class EmployeeBulkOnboardCreatedItem(BaseModel):
    row_number: int
    email: EmailStr
    password: str


class EmployeeBulkOnboardFailedItem(BaseModel):
    row_number: int
    email: str | None
    reason: str


class EmployeeBulkOnboardResponse(BaseModel):
    total_rows: int
    created_count: int
    failed_count: int
    created: list[EmployeeBulkOnboardCreatedItem]
    failed: list[EmployeeBulkOnboardFailedItem]


class EmployeeDesignationChangeRequest(BaseModel):
    designation: str


class EmployeeDesignationChangeResponse(BaseModel):
    employee_id: int
    designation: str
    department: str
    start_date: datetime
    end_date: datetime | None


class EmployeeOffboardResponse(BaseModel):
    employee_id: int
    status: str
    end_date: datetime
    closed_active_designation: bool

class EmployeeSearchResult(BaseModel):
    id: int
    name: str
    email: EmailStr
    designation: str | None
    department: str | None

class EmployeeSearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[EmployeeSearchResult]


class EmployeeListItem(BaseModel):
    id: int
    name: str
    email: EmailStr
    designation: str | None
    department: str | None
    status: str
    current_project: str | None


class EmployeeListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[EmployeeListItem]


class FreePoolEmployeeItem(BaseModel):
    id: int
    name: str
    email: EmailStr
    designation: str | None
    department: str | None
    days_in_pool: int


class FreePoolEmployeeListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[FreePoolEmployeeItem]


class EmployeeProfileSkill(BaseModel):
    id: int
    name: str
    domain: str
    skill_level: str


class EmployeeProfileCertification(BaseModel):
    id: int
    name: str
    certification_level: str
    certificate_url: str | None


class EmployeeProfileProject(BaseModel):
    id: int
    name: str
    status: str
    start_date: datetime | None
    end_date: datetime | None


class EmployeeProfileDesignationHistoryItem(BaseModel):
    id: int
    designation: str
    department: str
    start_date: datetime
    end_date: datetime | None


class EmployeeProfileResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    status: str
    start_date: datetime
    end_date: datetime | None
    image_url: str | None
    description: str | None
    current_designation: str | None
    current_department: str | None
    skills: list[EmployeeProfileSkill]
    certifications: list[EmployeeProfileCertification]
    current_project: EmployeeProfileProject | None
    designation_history: list[EmployeeProfileDesignationHistoryItem]


class SkillItem(BaseModel):
    id: int
    name: str
    domain: str


class SkillListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[SkillItem]
