import csv
from io import StringIO
from datetime import date, datetime, time

from fastapi import UploadFile
from pydantic import ValidationError

from exceptions import AlreadyExistsException, InvalidRequestException, NotFoundException
from repositories.admin_repository import AdminRepository
from serializers.admin import (
    EmployeeBulkOnboardCreatedItem, EmployeeBulkOnboardFailedItem,
    EmployeeBulkOnboardResponse, EmployeeDesignationChangeRequest, EmployeeDesignationChangeResponse,
    EmployeeListResponse, EmployeeOffboardResponse, EmployeeOnboardRequest, EmployeeOnboardResponse,
    EmployeeProfileResponse, EmployeeSearchResponse, SkillItem, SkillListResponse,
    FreePoolEmployeeListResponse,
)
from constants.response_constants import EMPLOYEE_ALREADY_EXISTS_MESSAGE, DESIGNATION_NOT_FOUND_MESSAGE
from storage_services.types import EmployeeSkillLevel, EmployeeStatus
from utils.password_utils import generate_random_password
from utils.employee_utils import (
    to_employee_list_item,
    to_employee_profile_response,
    to_employee_search_result,
    to_free_pool_employee_item,
)

class AdminService:

    _BULK_ONBOARD_REQUIRED_HEADERS = ["name", "email", "designation"]
    _CSV_CONTENT_TYPES = {"text/csv", "application/csv", "application/vnd.ms-excel"}

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(AdminService, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def __init__(self):
        self.admin_repository = AdminRepository()

    def onboard_employee(self, payload: EmployeeOnboardRequest) -> EmployeeOnboardResponse:
        existing_employee = self.admin_repository.get_employee_by_email(payload.email)
        if existing_employee:
            raise AlreadyExistsException(EMPLOYEE_ALREADY_EXISTS_MESSAGE)
        
        designation = self.admin_repository.get_designation_by_name(payload.designation)
        if not designation:
            raise NotFoundException(DESIGNATION_NOT_FOUND_MESSAGE)
        
        generated_password, hashed_password = generate_random_password()
        employee = self.admin_repository.create_employee(payload, hashed_password, designation)
        
        return EmployeeOnboardResponse(
            email=employee.email,
            password=generated_password
        )

    async def bulk_onboard_employees(self, file: UploadFile | None) -> EmployeeBulkOnboardResponse:
        rows = await self._parse_bulk_onboard_csv(file)
        created: list[EmployeeBulkOnboardCreatedItem] = []
        failed: list[EmployeeBulkOnboardFailedItem] = []

        for row_number, row in rows:
            email = row.get("email")
            try:
                if not row.get("name") or not row.get("email") or not row.get("designation"):
                    raise InvalidRequestException("name, email, and designation are required.")

                payload = EmployeeOnboardRequest(
                    name=row.get("name", ""),
                    email=email or "",
                    designation=row.get("designation", ""),
                )
                onboarded_employee = self.onboard_employee(payload)
                created.append(
                    EmployeeBulkOnboardCreatedItem(
                        row_number=row_number,
                        email=onboarded_employee.email,
                        password=onboarded_employee.password,
                    )
                )
            except ValidationError as exc:
                failed.append(
                    EmployeeBulkOnboardFailedItem(
                        row_number=row_number,
                        email=email,
                        reason=self._format_validation_error(exc),
                    )
                )
            except (AlreadyExistsException, NotFoundException, InvalidRequestException) as exc:
                failed.append(
                    EmployeeBulkOnboardFailedItem(
                        row_number=row_number,
                        email=email,
                        reason=str(exc),
                    )
                )

        return EmployeeBulkOnboardResponse(
            total_rows=len(rows),
            created_count=len(created),
            failed_count=len(failed),
            created=created,
            failed=failed,
        )

    async def _parse_bulk_onboard_csv(self, file: UploadFile | None) -> list[tuple[int, dict[str, str]]]:
        if file is None:
            raise InvalidRequestException("CSV file is required.")

        filename = file.filename or ""
        content_type = file.content_type or ""
        if not filename.lower().endswith(".csv") and content_type not in self._CSV_CONTENT_TYPES:
            raise InvalidRequestException("Only CSV files are allowed.")

        contents = await file.read()
        if not contents:
            raise InvalidRequestException("CSV file is empty.")

        try:
            decoded_contents = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise InvalidRequestException("CSV file must be UTF-8 encoded.")

        try:
            reader = csv.DictReader(StringIO(decoded_contents), strict=True)
            if reader.fieldnames != self._BULK_ONBOARD_REQUIRED_HEADERS:
                raise InvalidRequestException("CSV headers must be exactly: name, email, designation.")

            rows = []
            for row_number, row in enumerate(reader, start=2):
                if row.get(None) is not None:
                    raise InvalidRequestException("CSV rows must contain exactly: name, email, designation.")
                normalized_row = {
                    header: (row.get(header) or "").strip()
                    for header in self._BULK_ONBOARD_REQUIRED_HEADERS
                }
                rows.append((row_number, normalized_row))
        except csv.Error:
            raise InvalidRequestException("CSV file is malformed.")

        if not rows:
            raise InvalidRequestException("CSV file is empty.")

        return rows

    def _format_validation_error(self, exc: ValidationError) -> str:
        errors = exc.errors()
        if not errors:
            return "Invalid row data."

        first_error = errors[0]
        field = ".".join(str(part) for part in first_error.get("loc", []))
        message = first_error.get("msg", "Invalid value.")
        return f"{field}: {message}" if field else message

    def get_employee_profile(self, employee_id: int) -> EmployeeProfileResponse:
        employee = self.admin_repository.get_employee_profile_by_id(employee_id)
        if not employee:
            raise NotFoundException("Employee not found.")
        return to_employee_profile_response(employee)

    def change_employee_designation(
        self,
        employee_id: int,
        payload: EmployeeDesignationChangeRequest,
    ) -> EmployeeDesignationChangeResponse:
        employee = self.admin_repository.get_employee_with_current_designation_by_id(employee_id)
        if not employee:
            raise NotFoundException("Employee not found.")

        if employee.status != EmployeeStatus.WORKING:
            raise InvalidRequestException("Employee must be WORKING to change designation.")

        new_designation = self.admin_repository.get_designation_by_name(payload.designation)
        if not new_designation:
            raise NotFoundException(DESIGNATION_NOT_FOUND_MESSAGE)

        current_record = employee.current_designation_record
        if not current_record:
            raise InvalidRequestException("Employee does not have an active designation record.")

        if current_record.designation_id == new_designation.id:
            raise InvalidRequestException("Employee already has this designation.")

        if current_record.designation.department_id != new_designation.department_id:
            raise InvalidRequestException("New designation must belong to the employee's current department.")

        changed_at = datetime.utcnow()
        new_record = self.admin_repository.change_employee_designation(
            employee_id=employee.id,
            designation_id=new_designation.id,
            changed_at=changed_at,
        )

        return EmployeeDesignationChangeResponse(
            employee_id=employee.id,
            designation=new_designation.name,
            department=new_designation.department.name,
            start_date=new_record.start_date,
            end_date=new_record.end_date,
        )

    def offboard_employee(
        self,
        employee_id: int,
        end_date: date | None,
    ) -> EmployeeOffboardResponse:
        employee = self.admin_repository.get_employee_for_offboarding_by_id(employee_id)
        if not employee:
            raise NotFoundException("Employee not found.")

        if employee.status != EmployeeStatus.WORKING:
            raise InvalidRequestException("Employee must be WORKING to offboard.")

        if not employee.current_designation_record:
            raise InvalidRequestException("Employee does not have an active designation record.")

        active_project_map = next(
            (project_map for project_map in employee.project_maps if project_map.end_date is None),
            None,
        )
        if active_project_map:
            project_name = active_project_map.project.name if active_project_map.project else "a project"
            raise InvalidRequestException(
                f"Employee is currently assigned to project '{project_name}' and cannot be offboarded."
            )

        offboard_at = datetime.combine(end_date, time.min) if end_date else datetime.utcnow()
        self.admin_repository.offboard_employee(employee.id, offboard_at)

        return EmployeeOffboardResponse(
            employee_id=employee.id,
            status=EmployeeStatus.LEFT.value,
            end_date=offboard_at,
            closed_active_designation=True,
        )

    def search_employees(self, query: str, page: int, page_size: int) -> EmployeeSearchResponse:
        total, employees = self.admin_repository.search_employees(query, page, page_size)
        items = [to_employee_search_result(e) for e in employees]
        return EmployeeSearchResponse(total=total, page=page, page_size=page_size, items=items)

    def list_employees(
        self,
        status: EmployeeStatus | None,
        department: str | None,
        designation: str | None,
        skill: list[str] | None,
        page: int,
        page_size: int,
    ) -> EmployeeListResponse:
        skills = [s for s in skill if s] if skill else None

        total, employees = self.admin_repository.list_employees(
            status=status,
            department=department,
            designation=designation,
            skills=skills,
            page=page,
            page_size=page_size,
        )
        items = [to_employee_list_item(e) for e in employees]
        return EmployeeListResponse(total=total, page=page, page_size=page_size, items=items)

    def list_free_pool_employees(
        self,
        designation: str | None,
        skill: list[str] | None,
        skill_level: list[EmployeeSkillLevel] | None,
        sort: str | None,
        order: str | None,
        page: int,
        page_size: int,
    ) -> FreePoolEmployeeListResponse:
        designation_filter = designation.strip() if designation and designation.strip() else None
        skills = [s.strip() for s in skill if s and s.strip()] if skill else None
        skill_levels = skill_level if skill_level else None
        sort_filter = sort.strip().lower() if sort and sort.strip() else None
        order_filter = order.strip().lower() if order and order.strip() else "asc"

        if skill_levels and not skills:
            raise InvalidRequestException("skill is required when skill_level is provided.")

        if skills and skill_levels and len(skills) != len(skill_levels):
            raise InvalidRequestException("Each skill must have exactly one matching skill_level.")

        if sort_filter and sort_filter != "days_in_pool":
            raise InvalidRequestException("sort must be days_in_pool.")

        if order_filter not in {"asc", "desc"}:
            raise InvalidRequestException("order must be asc or desc.")

        total, employees = self.admin_repository.list_free_pool_employees(
            designation=designation_filter,
            skills=skills,
            skill_levels=skill_levels,
            page=page,
            page_size=page_size,
            paginate=sort_filter != "days_in_pool",
        )
        today = datetime.utcnow().date()
        items = [to_free_pool_employee_item(e, today) for e in employees]
        if sort_filter == "days_in_pool":
            if order_filter == "desc":
                items = sorted(items, key=lambda item: (-item.days_in_pool, item.id))
            else:
                items = sorted(items, key=lambda item: (item.days_in_pool, item.id))
            start = (page - 1) * page_size
            items = items[start:start + page_size]
        return FreePoolEmployeeListResponse(total=total, page=page, page_size=page_size, items=items)

    def list_skills(
        self,
        domain: str | None,
        page: int,
        page_size: int,
    ) -> SkillListResponse:
        total, skills = self.admin_repository.list_skills(
            domain=domain,
            page=page,
            page_size=page_size,
        )
        items = [
            SkillItem(id=skill.id, name=skill.name, domain=skill.domain)
            for skill in skills
        ]
        return SkillListResponse(total=total, page=page, page_size=page_size, items=items)
