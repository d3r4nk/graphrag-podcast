import re
from typing import Any

from neo4j import GraphDatabase

from config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER

_WRITE_KEYWORDS = re.compile(
    r"\b(CREATE|MERGE|DELETE|SET|REMOVE|DROP|LOAD\s+CSV)\b|\bCALL\s+dbms\b",
    re.IGNORECASE,
)


class GraphDB:
    def __init__(self, uri: str = NEO4J_URI, user: str = NEO4J_USER, password: str = NEO4J_PASSWORD):
        if not password:
            raise ValueError("NEO4J_PASSWORD chưa được đặt")
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self) -> None:
        self.driver.close()

    def verify_connectivity(self) -> None:
        self.driver.verify_connectivity()

    def execute(self, query: str, params: dict | None = None, timeout: float = 60) -> list[dict]:
        with self.driver.session() as session:
            result = session.run(query, params or {}, timeout=timeout)
            return [record.data() for record in result]

    def execute_write(self, query: str, params: dict | None = None, timeout: float = 60) -> list[dict]:
        with self.driver.session() as session:
            result = session.execute_write(
                lambda tx: list(tx.run(query, params or {}, timeout=timeout))
            )
            return [record.data() for record in result]

    def run_readonly(self, query: str, params: dict | None = None, timeout: float = 5) -> list[dict]:
        stripped = query.strip()
        if not stripped or ";" in stripped or _WRITE_KEYWORDS.search(stripped):
            raise ValueError("Chỉ chấp nhận một truy vấn Cypher chỉ đọc")
        if not re.match(r"(?is)^(MATCH|WITH|RETURN|UNWIND|OPTIONAL\s+MATCH)\b", stripped):
            raise ValueError("Truy vấn chỉ đọc phải bắt đầu bằng MATCH, WITH, RETURN hoặc UNWIND")
        with self.driver.session(default_access_mode="READ") as session:
            result = session.run(stripped, params or {}, timeout=timeout)
            return [record.data() for record in result]

    def apply_schema(self, schema_path: str = "neo4j/schema.cypher") -> None:
        schema = open(schema_path, encoding="utf-8").read()
        for statement in schema.split(";"):
            if statement.strip():
                self.execute_write(statement)
