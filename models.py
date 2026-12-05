import datetime as dt
from typing import ClassVar, Optional
from flask_sqlalchemy import SQLAlchemy
from flask_sqlalchemy.query import Query
from sqlalchemy import String, Integer, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)

DIVISIONS = [
    "Food",
    "Non Food",
    "Perishable",
    "Logistik 1",
    "Logistik 2",
    "Member Service",
    "Member Relation"
]


class Employee(db.Model):
    __tablename__ = 'employees'
    query: ClassVar[Query]

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nik: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    division: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    def __init__(self, *, nik: str, name: str, division: str, is_active: bool = True) -> None:
        self.nik = nik
        self.name = name
        self.division = division
        self.is_active = is_active


class BreakLog(db.Model):
    __tablename__ = 'break_logs'
    query: ClassVar[Query]

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey('employees.id'), nullable=False)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    break_out: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    break_in: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    duration_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='OUT')
    security_post: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    employee: Mapped["Employee"] = relationship("Employee", backref="logs")

    def __init__(
        self,
        *,
        employee_id: int,
        date: dt.date,
        break_out: Optional[dt.datetime] = None,
        break_in: Optional[dt.datetime] = None,
        duration_minutes: Optional[int] = None,
        status: str = 'OUT',
        security_post: Optional[str] = None,
    ) -> None:
        self.employee_id = employee_id
        self.date = date
        self.break_out = break_out
        self.break_in = break_in
        self.duration_minutes = duration_minutes
        self.status = status
        self.security_post = security_post