"""Skills the user wrote for Eve."""

from app.db import SqlClient
from app.db.sql.eve_skills import EVE_SKILLS
from app.repositories.user_rows import UserRows


class EveSkillRepository:
    def __init__(self, database: SqlClient, user_id: str):
        rows = UserRows(database, EVE_SKILLS, user_id)
        self.list = rows.list
        self.count = rows.count
        self.get = rows.get
        self.create = rows.create
        self.update = rows.update
        self.delete = rows.soft_delete
