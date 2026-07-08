from datetime import date

from fastapi import APIRouter, File, Query, Request, UploadFile
from fastapi import status as fastapi_status
from fastapi.responses import JSONResponse

from serializers.admin import EmployeeDesignationChangeRequest, EmployeeOnboardRequest
from serializers.response import APIResponse
from services.admin_service import AdminService
from middlewares.authorization import requires_admin_role
from storage_services.types import EmployeeSkillLevel, EmployeeStatus
from constants.response_constants import (
    EMPLOYEE_BULK_ONBOARD_SUCCESS_MESSAGE,
    EMPLOYEE_LIST_SUCCESS_MESSAGE,
    EMPLOYEE_DESIGNATION_CHANGED_SUCCESS_MESSAGE,
    EMPLOYEE_OFFBOARD_SUCCESS_MESSAGE,
    EMPLOYEE_ONBOARD_SUCCESS_MESSAGE,
    EMPLOYEE_PROFILE_FETCH_SUCCESS_MESSAGE,
    EMPLOYEE_SEARCH_SUCCESS_MESSAGE,
    FREE_POOL_EMPLOYEE_LIST_SUCCESS_MESSAGE,
    SKILL_LIST_SUCCESS_MESSAGE,
)
from exceptions import InvalidRequestException
from constants.exception_constants import (
    INVALID_PAGINATION_MESSAGE,
    MISSING_QUERY_PARAM_MESSAGE,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"]
)

admin_service = AdminService()

@router.get("/skills", response_model=APIResponse)
async def list_skills(
    domain: str | None = None,
    page: int = 1,
    page_size: int = 10,
):
    if page < 1 or page_size < 1:
        raise InvalidRequestException(INVALID_PAGINATION_MESSAGE)

    result = admin_service.list_skills(
        domain=domain,
        page=page,
        page_size=page_size,
    )
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=SKILL_LIST_SUCCESS_MESSAGE,
            data=result.model_dump()
        ).model_dump()
    )

@router.get("/pool", response_model=APIResponse)
@requires_admin_role()
async def list_free_pool_employees(
    request: Request,
    designation: str | None = None,
    skill: list[str] | None = Query(default=None),
    skill_level: list[EmployeeSkillLevel] | None = Query(default=None),
    sort: str | None = None,
    order: str | None = None,
    page: int = 1,
    page_size: int = 10,
):
    if page < 1 or page_size < 1:
        raise InvalidRequestException(INVALID_PAGINATION_MESSAGE)

    result = admin_service.list_free_pool_employees(
        designation=designation,
        skill=skill,
        skill_level=skill_level,
        sort=sort,
        order=order,
        page=page,
        page_size=page_size,
    )
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=FREE_POOL_EMPLOYEE_LIST_SUCCESS_MESSAGE,
            data=result.model_dump()
        ).model_dump()
    )

@router.get("/employees/search", response_model=APIResponse)
@requires_admin_role()
async def search_employees(
    request: Request,
    query: str | None = None,
    page: int = 1,
    page_size: int = 10
):
    if query is None:
        raise InvalidRequestException(MISSING_QUERY_PARAM_MESSAGE)
    
    result = admin_service.search_employees(query, page, page_size)
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_SEARCH_SUCCESS_MESSAGE,
            data=result.model_dump()
        ).model_dump()
    )

@router.get("/employees", response_model=APIResponse)
@requires_admin_role()
async def list_employees(
    request: Request,
    status: EmployeeStatus | None = None,
    department: str | None = None,
    designation: str | None = None,
    skill: list[str] | None = Query(default=None),
    page: int = 1,
    page_size: int = 10,
):
    if page < 1 or page_size < 1:
        raise InvalidRequestException(INVALID_PAGINATION_MESSAGE)

    result = admin_service.list_employees(
        status=status,
        department=department,
        designation=designation,
        skill=skill,
        page=page,
        page_size=page_size,
    )
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_LIST_SUCCESS_MESSAGE,
            data=result.model_dump()
        ).model_dump()
    )

@router.get("/employees/{employee_id}", response_model=APIResponse)
@requires_admin_role()
async def get_employee_profile(request: Request, employee_id: int):
    result = admin_service.get_employee_profile(employee_id)
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_PROFILE_FETCH_SUCCESS_MESSAGE,
            data=result.model_dump(mode="json")
        ).model_dump()
    )

@router.put("/employees/{employee_id}/offboard", response_model=APIResponse)
@requires_admin_role()
async def offboard_employee(
    request: Request,
    employee_id: int,
    end_date: date | None = None,
):
    result = admin_service.offboard_employee(employee_id, end_date)
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_OFFBOARD_SUCCESS_MESSAGE,
            data=result.model_dump(mode="json")
        ).model_dump()
    )

@router.put("/employees/{employee_id}/designation", response_model=APIResponse)
@requires_admin_role()
async def change_employee_designation(
    request: Request,
    employee_id: int,
    payload: EmployeeDesignationChangeRequest,
):
    result = admin_service.change_employee_designation(employee_id, payload)
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_DESIGNATION_CHANGED_SUCCESS_MESSAGE,
            data=result.model_dump(mode="json")
        ).model_dump()
    )

@router.post("/employees/bulk-onboard", response_model=APIResponse)
@requires_admin_role()
async def bulk_onboard_employees(
    request: Request,
    file: UploadFile | None = File(default=None),
):
    result = await admin_service.bulk_onboard_employees(file)
    return JSONResponse(
        status_code=fastapi_status.HTTP_200_OK,
        content=APIResponse(
            message=EMPLOYEE_BULK_ONBOARD_SUCCESS_MESSAGE,
            data=result.model_dump()
        ).model_dump()
    )

@router.post("/employees", response_model=APIResponse)
@requires_admin_role()
async def onboard_employee(request: Request, payload: EmployeeOnboardRequest):
    onboard_response = admin_service.onboard_employee(payload)
    return JSONResponse(
        status_code=fastapi_status.HTTP_201_CREATED,
        content=APIResponse(
            message=EMPLOYEE_ONBOARD_SUCCESS_MESSAGE,
            data=onboard_response.model_dump()
        ).model_dump()
    )
