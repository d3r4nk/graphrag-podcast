import pytest

from backend.graphdb import GraphDB


def test_readonly_rejects_mutations_before_database_access():
    database = GraphDB.__new__(GraphDB)
    for query in (
        "MATCH (n) SET n.x = 1 RETURN n",
        "CALL dbms.listConfig()",
        "LOAD CSV FROM 'file:///x' AS row RETURN row",
        "MATCH (n); MATCH (m) RETURN m",
    ):
        with pytest.raises(ValueError):
            database.run_readonly(query)
