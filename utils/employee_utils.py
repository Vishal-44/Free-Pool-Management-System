from datetime import date

from storage_services.db_models import Employee
from serializers.admin import (
    EmployeeListItem,
    EmployeeProfileCertification,
    EmployeeProfileDesignationHistoryItem,
    EmployeeProfileProject,
    EmployeeProfileResponse,
    EmployeeProfileSkill,
    EmployeeSearchResult,
    FreePoolEmployeeItem,
)


def to_employee_search_result(employee: Employee) -> EmployeeSearchResult:
    return EmployeeSearchResult(
        id=employee.id,
        name=employee.name,
        email=employee.email,
        designation=employee.current_designation.name if employee.current_designation else None,
        department=employee.current_department.name if employee.current_department else None,
    )


def to_employee_list_item(employee: Employee) -> EmployeeListItem:
    designation_record = employee.current_designation_record
    designation = designation_record.designation if designation_record else None
    department = designation.department if designation else None

    current_project_map = next(
        (m for m in employee.project_maps if m.end_date is None),
        None,
    )

    return EmployeeListItem(
        id=employee.id,
        name=employee.name,
        email=employee.email,
        designation=designation.name if designation else None,
        department=department.name if department else None,
        status=employee.status.value,
        current_project=current_project_map.project.name if current_project_map else None,
    )


def to_free_pool_employee_item(employee: Employee, today: date) -> FreePoolEmployeeItem:
    designation_record = employee.current_designation_record
    designation = designation_record.designation if designation_record else None
    department = designation.department if designation else None

    latest_completed_project_map = max(
        (m for m in employee.project_maps if m.end_date is not None),
        key=lambda m: m.end_date,
        default=None,
    )
    pool_started_at = (
        latest_completed_project_map.end_date
        if latest_completed_project_map
        else employee.start_date
    )
    days_in_pool = max((today - pool_started_at.date()).days, 0)

    return FreePoolEmployeeItem(
        id=employee.id,
        name=employee.name,
        email=employee.email,
        designation=designation.name if designation else None,
        department=department.name if department else None,
        days_in_pool=days_in_pool,
    )


def to_employee_profile_response(employee: Employee) -> EmployeeProfileResponse:
    current_project_map = next(
        (m for m in employee.project_maps if m.end_date is None),
        None,
    )
    current_project = None
    if current_project_map:
        current_project = EmployeeProfileProject(
            id=current_project_map.project.id,
            name=current_project_map.project.name,
            status=current_project_map.project.status.value,
            start_date=current_project_map.start_date,
            end_date=current_project_map.end_date,
        )

    return EmployeeProfileResponse(
        id=employee.id,
        name=employee.name,
        email=employee.email,
        status=employee.status.value,
        start_date=employee.start_date,
        end_date=employee.end_date,
        image_url=employee.image_url,
        description=employee.description,
        current_designation=employee.current_designation.name if employee.current_designation else None,
        current_department=employee.current_department.name if employee.current_department else None,
        skills=[
            EmployeeProfileSkill(
                id=skill_map.skill.id,
                name=skill_map.skill.name,
                domain=skill_map.skill.domain,
                skill_level=skill_map.skill_level.value,
            )
            for skill_map in employee.skill_maps
        ],
        certifications=[
            EmployeeProfileCertification(
                id=certification_map.certification.id,
                name=certification_map.certification.name,
                certification_level=certification_map.certification.certification_level.value,
                certificate_url=certification_map.certificate_url,
            )
            for certification_map in employee.certification_maps
        ],
        current_project=current_project,
        designation_history=[
            EmployeeProfileDesignationHistoryItem(
                id=record.id,
                designation=record.designation.name,
                department=record.designation.department.name,
                start_date=record.start_date,
                end_date=record.end_date,
            )
            for record in employee.designation_records
        ],
    )
