"""A stand-in plug-in schema for geoapps-db's own tests (#48): one table, one branch.

It follows the contract of docs/design/06-plug-ins.md: ``SCHEMA``, its own
``metadata``, tables only in that schema, a foreign key to a core table by its
``Column``, and revisions in ``migrations/versions/``.
"""

from sqlalchemy import BigInteger, ForeignKey, MetaData, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from geoapps_db.models import NAMING
from geoapps_db.models.base import CreatedMixin, IdMixin
from geoapps_db.models.ref import Source

SCHEMA = "testplug"


class PluginBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING, schema=SCHEMA)


metadata = PluginBase.metadata


class Note(IdMixin, CreatedMixin, PluginBase):
    """A note on a source, the kind of state a plug-in keeps of its own."""

    __tablename__ = "note"

    source_id: Mapped[int] = mapped_column(BigInteger, ForeignKey(Source.__table__.c.id))
    body: Mapped[str] = mapped_column(Text)
