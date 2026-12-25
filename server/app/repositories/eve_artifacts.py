"""What Eve made for the user, such as documents and presentations."""

from app.db import SqlClient
from app.db.sql.eve_artifacts import EVE_ARTIFACT_SUMMARIES, EVE_ARTIFACTS
from app.repositories.user_rows import UserRows


class EveArtifactRepository:
    def __init__(self, database: SqlClient, user_id: str):
        rows = UserRows(database, EVE_ARTIFACTS, user_id)
        summaries = UserRows(database, EVE_ARTIFACT_SUMMARIES, user_id)
        self.get = rows.get
        self.create = rows.create
        self.update = rows.update
        self.delete = rows.soft_delete
        self.page_of_summaries = summaries.page
