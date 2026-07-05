from datetime import date, datetime, time

from exceptions import AlreadyExistsException, InvalidRequestException, NotFoundException
from repositories.admin_repository import AdminRepository
from serializers.admin import (
    EmployeeDesignationChangeRequest, EmployeeDesignationChangeResponse,
    EmployeeListResponse, EmployeeOffboardResponse, EmployeeOnboardRequest, EmployeeOnboardResponse,
    EmployeeProfileResponse, EmployeeSearchResponse, SkillItem, SkillListResponse,
)
from constants.response_constants import EMPLOYEE_ALREADY_EXISTS_MESSAGE, DESIGNATION_NOT_FOUND_MESSAGE
from storage_services.types import EmployeeStatus
from utils.password_utils import generate_random_password
from utils.employee_utils import (
    to_employee_list_item,
    to_employee_profile_response,
    to_employee_search_result,
)

class AdminService:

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
