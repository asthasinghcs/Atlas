from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class EdgarFiling(Base):
    __tablename__ = "edgar_filings"

    accession: Mapped[str] = mapped_column(String(20), primary_key=True)
    cik: Mapped[int] = mapped_column(index=True)
    form: Mapped[str] = mapped_column(String(5))
    filed: Mapped[date] = mapped_column(Date)
    period: Mapped[date] = mapped_column(Date)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), unique=True)
