import os
import uuid
from sqlalchemy import create_engine, MetaData, Table, Column, String, Text, JSON, select
from sqlalchemy.pool import StaticPool

class PassportStore:
    def __init__(self, url: str):
        kwargs = {}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
            if ":memory:" in url:
                kwargs["poolclass"] = StaticPool
        self.engine = create_engine(url, **kwargs)
        meta = MetaData()
        self.table = Table("passports", meta,
            Column("id", String(36), primary_key=True),
            Column("evaluated_at", String(40), nullable=False, index=True),
            Column("passport", JSON, nullable=False))
        meta.create_all(self.engine)
    def save(self, passport):
        key = str(uuid.uuid4())
        with self.engine.begin() as connection:
            connection.execute(self.table.insert().values(id=key, evaluated_at=passport["evaluated_at"], passport=passport))
        return key
    def recent(self):
        with self.engine.connect() as connection:
            rows = connection.execute(select(self.table).order_by(self.table.c.evaluated_at.desc()).limit(30)).mappings()
            return [{"id": row["id"], "evaluated_at": row["passport"]["evaluated_at"],
                     "project": row["passport"]["input"]["project"], "target_commit": row["passport"]["input"]["target_commit"],
                     "source": row["passport"]["input"]["source"], "verdict": row["passport"]["verdict"],
                     "blockers": row["passport"]["blockers"]} for row in rows]
    def get(self, key):
        with self.engine.connect() as connection:
            row = connection.execute(select(self.table.c.passport).where(self.table.c.id == key)).scalar_one_or_none()
        return row
