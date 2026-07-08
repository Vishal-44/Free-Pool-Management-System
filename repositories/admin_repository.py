from datetime import datetime
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from storage_services.database_service import DatabaseService
from storage_services.db_models import (
    Certification, Department, Designation, DesignationRecord, Employee,
    EmployeeCertificationMap, EmployeeSkillMap, ProjectEmployeeMap, Skill,
)
from storage_services.types import EmployeeSkillLevel, EmployeeStatus
from serializers.admin import EmployeeOnboardRequest

class AdminRepository(DatabaseService):

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(AdminRepository, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def get_employee_by_email(self, email: str) -> Employee | None:
        with self.get_session() as session:
            return session.query(Employee).filter(Employee.email == email).first()

    def get_employee_with_current_designation_by_id(self, employee_id: int) -> Employee | None:
        with self.get_session() as session:
            return (
                session.query(Employee)
                .options(
                    selectinload(Employee.designation_records)
                        .joinedload(DesignationRecord.designation)
                        .joinedload(Designation.department),
                )
                .filter(Employee.id == employee_id)
                .first()
            )

    def get_employee_for_offboarding_by_id(self, employee_id: int) -> Employee | None:
        with self.get_session() as session:
            return (
                session.query(Employee)
                .options(
                    selectinload(Employee.designation_records)
                        .joinedload(DesignationRecord.designation)
                        .joinedload(Designation.department),
                    selectinload(Employee.project_maps)
                        .joinedload(ProjectEmployeeMap.project),
                )
                .filter(Employee.id == employee_id)
                .first()
            )

    def get_employee_profile_by_id(self, employee_id: int) -> Employee | None:
        with self.get_session() as session:
            return (
                session.query(Employee)
                .options(
                    selectinload(Employee.designation_records)
                        .joinedload(DesignationRecord.designation)
                        .joinedload(Designation.department),
                    selectinload(Employee.skill_maps)
                        .joinedload(EmployeeSkillMap.skill),
                    selectinload(Employee.certification_maps)
                        .joinedload(EmployeeCertificationMap.certification),
                    selectinload(Employee.project_maps)
                        .joinedload(ProjectEmployeeMap.project),
                )
                .filter(Employee.id == employee_id)
                .first()
            )

    def create_employee(self, payload: EmployeeOnboardRequest, password: str, designation: Designation) -> Employee:
        with self.get_session() as session:
            employee = Employee(
                name=payload.name,
                email=payload.email,
                password=password,
                start_date=datetime.utcnow()
            )
            session.add(employee)
            session.flush()
            employee.designation_records.append(
                DesignationRecord(
                    employee_id=employee.id,
                    designation_id=designation.id
                )
            )
            return employee
    
    def get_designation_by_name(self, name: str) -> Designation | None:
        with self.get_session() as session:
            return (
                session.query(Designation)
                .options(joinedload(Designation.department))
                .filter(Designation.name == name)
                .first()
            )

    def change_employee_designation(
        self,
        employee_id: int,
        designation_id: int,
        changed_at: datetime,
    ) -> DesignationRecord:
        with self.get_session() as session:
            employee = (
                session.query(Employee)
                .options(selectinload(Employee.designation_records))
                .filter(Employee.id == employee_id)
                .first()
            )
            current_record = employee.current_designation_record
            current_record.end_date = changed_at

            new_record = DesignationRecord(
                employee_id=employee.id,
                designation_id=designation_id,
                start_date=changed_at,
            )
            session.add(new_record)
            session.flush()
            return new_record

    def offboard_employee(self, employee_id: int, offboard_at: datetime) -> Employee:
        with self.get_session() as session:
            employee = (
                session.query(Employee)
                .options(selectinload(Employee.designation_records))
                .filter(Employee.id == employee_id)
                .first()
            )

            employee.status = EmployeeStatus.LEFT
            employee.end_date = offboard_at
            employee.current_designation_record.end_date = offboard_at
            session.flush()
            return employee

    def search_employees(self, query: str, page: int, page_size: int) -> tuple[int, list[Employee]]:
        with self.get_session() as session:
            query = f"%{query}%"
            base = (
                session.query(Employee)
                .options(
                    selectinload(Employee.designation_records)
                        .joinedload(DesignationRecord.designation)
                        .joinedload(Designation.department),
                )
                .distinct()
                .outerjoin(Employee.skill_maps)
                .outerjoin(EmployeeSkillMap.skill)
                .outerjoin(Employee.certification_maps)
                .outerjoin(EmployeeCertificationMap.certification)
                .filter(
                    or_(
                        Employee.name.ilike(query),
                        Employee.email.ilike(query),
                        Skill.name.ilike(query),
                        Certification.name.ilike(query),
                    )
                )
            )
            total = base.count()
            employees = base.offset((page - 1) * page_size).limit(page_size).all()
            return total, employees

    def list_employees(
        self,
        status: EmployeeStatus | None,
        department: str | None,
        designation: str | None,
        skills: list[str] | None,
        page: int,
        page_size: int,
    ) -> tuple[int, list[Employee]]:
        with self.get_session() as session:
            base = session.query(Employee).options(
                selectinload(Employee.designation_records)
                    .joinedload(DesignationRecord.designation)
                    .joinedload(Designation.department),
                selectinload(Employee.project_maps)
                    .joinedload(ProjectEmployeeMap.project),
            )

            if department is not None or designation is not None:
                base = (
                    base
                    .join(Employee.designation_records)
                    .filter(DesignationRecord.end_date.is_(None))
                    .join(DesignationRecord.designation)
                )
                if designation is not None:
                    base = base.filter(func.lower(Designation.name) == designation.lower())
                if department is not None:
                    base = base.join(Designation.department).filter(
                        func.lower(Department.name) == department.lower()
                    )

            if skills:
                # AND across skills: employee must have every skill listed.
                distinct_skills = list({s.lower() for s in skills})
                skill_match_subquery = (
                    session.query(EmployeeSkillMap.employee_id)
                    .join(EmployeeSkillMap.skill)
                    .filter(func.lower(Skill.name).in_(distinct_skills))
                    .group_by(EmployeeSkillMap.employee_id)
                    .having(func.count(func.distinct(Skill.id)) == len(distinct_skills))
                )
                base = base.filter(Employee.id.in_(skill_match_subquery))

            if status is not None:
                base = base.filter(Employee.status == status)

            base = base.distinct()

            total = base.count()
            employees = (
                base.order_by(Employee.id)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                    .all()
            )
            return total, employees

    def list_free_pool_employees(
        self,
        designation: str | None,
        skills: list[str] | None,
        skill_levels: list[EmployeeSkillLevel] | None,
        page: int,
        page_size: int,
        paginate: bool = True,
    ) -> tuple[int, list[Employee]]:
        with self.get_session() as session:
            base = (
                session.query(Employee)
                .options(
                    selectinload(Employee.designation_records)
                        .joinedload(DesignationRecord.designation)
                        .joinedload(Designation.department),
                    selectinload(Employee.project_maps)
                        .joinedload(ProjectEmployeeMap.project),
                )
                .filter(Employee.status == EmployeeStatus.WORKING)
                .filter(
                    ~Employee.project_maps.any(ProjectEmployeeMap.end_date.is_(None))
                )
            )

            if designation:
                designation_match_subquery = (
                    session.query(DesignationRecord.employee_id)
                    .join(DesignationRecord.designation)
                    .filter(DesignationRecord.end_date.is_(None))
                    .filter(func.lower(Designation.name) == designation.lower())
                )
                base = base.filter(Employee.id.in_(designation_match_subquery))

            if skills:
                for index, skill in enumerate(skills):
                    skill_match_subquery = (
                        session.query(EmployeeSkillMap.employee_id)
                        .join(EmployeeSkillMap.skill)
                        .filter(func.lower(Skill.name) == skill.lower())
                    )
                    if skill_levels:
                        skill_match_subquery = skill_match_subquery.filter(
                            EmployeeSkillMap.skill_level == skill_levels[index]
                        )
                    base = base.filter(Employee.id.in_(skill_match_subquery))

            total = base.count()
            query = base.order_by(Employee.id)
            if paginate:
                query = query.offset((page - 1) * page_size).limit(page_size)
            employees = query.all()
            return total, employees

    def list_skills(
        self,
        domain: str | None,
        page: int,
        page_size: int,
    ) -> tuple[int, list[Skill]]:
        with self.get_session() as session:
            base = session.query(Skill)

            if domain is not None:
                base = base.filter(func.lower(Skill.domain) == domain.lower())

            total = base.count()
            skills = (
                base.order_by(Skill.domain, Skill.name)
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                    .all()
            )
            return total, skills
