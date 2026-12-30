"""Shared Core relational tables (core_*) owned by the platform registry."""

from sqlalchemy import Boolean, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CoreInstitution(Base):
    __tablename__ = "core_institutions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    accreditation_body: Mapped[str] = mapped_column(String(32), default="NBA")


class CoreDepartment(Base):
    __tablename__ = "core_departments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("core_institutions.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)


class CoreProgram(Base):
    __tablename__ = "core_programs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("core_departments.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    degree_type: Mapped[str] = mapped_column(String(64), default="B.Tech")


class CoreUser(Base):
    __tablename__ = "core_users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("core_departments.id"), nullable=True)
    roll_number: Mapped[str | None] = mapped_column(String(64), nullable=True)


class CoreCourse(Base):
    __tablename__ = "core_courses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("core_programs.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    semester: Mapped[int] = mapped_column(default=3)
    academic_year: Mapped[str] = mapped_column(String(32), default="2026-27")
    version: Mapped[str] = mapped_column(String(32), default="v1.0")
    department_name: Mapped[str] = mapped_column(String(160), default="Computer Engineering")
    coordinator_name: Mapped[str] = mapped_column(String(160), default="Dr. Ananya Kulkarni")
    mapping_status: Mapped[str] = mapped_column(String(32), default="Draft")
    approved_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    hod_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    coordinator_id: Mapped[str | None] = mapped_column(ForeignKey("core_users.id"), nullable=True)
    prerequisite_course_ids: Mapped[list] = mapped_column(JSON, default=list)


class CoreCourseInstructor(Base):
    __tablename__ = "core_course_instructors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), nullable=False)
    faculty_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), nullable=False)
    section_name: Mapped[str] = mapped_column(String(16), default="A")
    is_coordinator: Mapped[bool] = mapped_column(Boolean, default=False)


class CoreEnrollment(Base):
    __tablename__ = "core_enrollments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("core_courses.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(ForeignKey("core_users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")


class CoreProgramOutcome(Base):
    __tablename__ = "core_program_outcomes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("core_programs.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    po_type: Mapped[str] = mapped_column(String(8), default="PO")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
