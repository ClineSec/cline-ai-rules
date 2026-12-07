"""Service dependency map for outage triage.

The nightly job reads the runbook articles, has the model pull out the services, data stores,
and queues each one depends on, and writes them to the ops Neo4j graph. During an outage the
triage bot asks which services sit downstream of the one that is down.
"""

import os

from langchain_core.documents import Document
from langchain_experimental.graph_transformers import LLMGraphTransformer
from langchain_neo4j import Neo4jGraph
from langchain_openai import ChatOpenAI
from neo4j import READ_ACCESS, GraphDatabase

from .llm import PLANNER_MODEL, openai_client

SERVICE_GRAPH = Neo4jGraph(
    url=os.environ.get("HELPDESK_GRAPH_URL", "bolt://service-graph.helpdesk.invalid:7687"),
    username=os.environ.get("HELPDESK_GRAPH_USER", "helpdesk"),
    password=os.environ.get("HELPDESK_GRAPH_PASSWORD", ""),
    refresh_schema=False,
)

# Node kinds the ops dashboard knows how to draw, keyed by what the extractor calls them.
NODE_KINDS = {"Service": "Service", "Database": "Database", "Queue": "Queue", "Team": "Team"}

UPSERT_DEPENDENCY = (
    "MERGE (a:Service {{name: '{source}'}}) "
    "MERGE (b:{kind} {{name: '{target}'}}) "
    "MERGE (a)-[:DEPENDS_ON]->(b)"
)

CONSOLE_PROMPT = (
    "You write Cypher for the ops service graph. Nodes: Service, Database, Queue, Team "
    "(all with a name property). Relationships: DEPENDS_ON, OWNED_BY. Reply with one read-only "
    "query and nothing else."
)

DOWNSTREAM = (
    "MATCH (s:Service {name: $name})<-[:DEPENDS_ON*1..3]-(d:Service) "
    "RETURN DISTINCT d.name AS name ORDER BY name"
)


def _quote(value: str) -> str:
    # Runbook names sometimes carry an apostrophe ("Billing's queue").
    return value.replace("'", "\\'")


def _write_tx(tx, statement: str) -> None:
    tx.run(statement).consume()


def _link_owner(tx, service: str, team: str) -> None:
    tx.run(
        "MATCH (s:Service {name: $service}) MERGE (t:Team {name: $team}) MERGE (s)-[:OWNED_BY]->(t)",
        service=service,
        team=team,
    ).consume()


def _extractor() -> LLMGraphTransformer:
    return LLMGraphTransformer(
        llm=ChatOpenAI(model=PLANNER_MODEL, temperature=0),
        allowed_nodes=list(NODE_KINDS),
        allowed_relationships=["DEPENDS_ON"],
    )


def sync_runbooks(articles: dict[str, str], graph: Neo4jGraph = SERVICE_GRAPH) -> int:
    """Nightly: rebuild the dependency edges from the current runbook text."""
    docs = [Document(page_content=body, metadata={"article": slug}) for slug, body in articles.items()]
    written = 0
    for graph_doc in _extractor().convert_to_graph_documents(docs):
        for dep in graph_doc.relationships:
            kind = NODE_KINDS.get(dep.target.type, "Service")
            graph.query(UPSERT_DEPENDENCY.format(source=_quote(dep.source.id), kind=kind, target=_quote(dep.target.id)))
            written += 1
    return written


def downstream_of(outage_report: str, graph: Neo4jGraph = SERVICE_GRAPH) -> list[str]:
    """Which services depend on the one this outage report is about."""
    resp = openai_client.chat.completions.create(
        model=PLANNER_MODEL,
        messages=[
            {"role": "system", "content": "Name the one service this outage report is about. Reply with the name only."},
            {"role": "user", "content": outage_report},
        ],
    )
    service = resp.choices[0].message.content.strip()
    rows = graph.query(DOWNSTREAM, params={"name": service})
    return [row["name"] for row in rows]


class OnCallGraphConsole:
    """The `/graph` command in the on-call channel: engineers ask about the service map in plain
    words and the model writes the query. Runs on a read session, so it can't change the map."""

    def __init__(self) -> None:
        self._bolt = GraphDatabase.driver(
            os.environ.get("HELPDESK_GRAPH_URL", "bolt://service-graph.helpdesk.invalid:7687"),
            auth=(os.environ.get("HELPDESK_GRAPH_USER", "helpdesk"), os.environ.get("HELPDESK_GRAPH_PASSWORD", "")),
        )

    def ask(self, question: str) -> list[dict]:
        resp = openai_client.chat.completions.create(
            model=PLANNER_MODEL,
            messages=[
                {"role": "system", "content": CONSOLE_PROMPT},
                {"role": "user", "content": question},
            ],
        )
        cypher = resp.choices[0].message.content.strip().strip("`")
        with self._bolt.session(default_access_mode=READ_ACCESS) as s:
            return s.run(cypher).data()

    def owners_of(self, service: str) -> list[str]:
        with self._bolt.session(default_access_mode=READ_ACCESS) as s:
            rows = s.run("MATCH (:Service {name: $name})-[:OWNED_BY]->(t:Team) RETURN t.name AS team", name=service)
            return [row["team"] for row in rows]

    def record_handoff(self, service: str, handoff_note: str) -> None:
        """After a handoff, record which team now owns the service, as the outgoing engineer
        wrote it up."""
        resp = openai_client.chat.completions.create(
            model=PLANNER_MODEL,
            messages=[
                {"role": "system", "content": "Which team takes over this service? Reply with the team name only."},
                {"role": "user", "content": handoff_note},
            ],
        )
        team = resp.choices[0].message.content.strip()
        statement = (
            "MATCH (s:Service {name: '%s'}) "
            "OPTIONAL MATCH (s)-[old:OWNED_BY]->() DELETE old "
            "MERGE (t:Team {name: '%s'}) MERGE (s)-[:OWNED_BY]->(t)" % (_quote(service), _quote(team))
        )
        with self._bolt.session() as s:
            s.execute_write(_write_tx, statement)

    def add_owner(self, service: str, handoff_note: str) -> None:
        resp = openai_client.chat.completions.create(
            model=PLANNER_MODEL,
            messages=[
                {"role": "system", "content": "Which team takes over this service? Reply with the team name only."},
                {"role": "user", "content": handoff_note},
            ],
        )
        with self._bolt.session() as s:
            s.execute_write(_link_owner, service, resp.choices[0].message.content.strip())

    def close(self) -> None:
        self._bolt.close()
