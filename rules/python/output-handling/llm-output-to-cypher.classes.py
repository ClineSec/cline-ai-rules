"""Graph clients held on an instance or opened under ordinary names: a repository class sets
them up once and its methods run model-written Cypher through them."""

import os

from falkordb import FalkorDB
from langchain_neo4j import Neo4jGraph
from llama_index.core import VectorStoreIndex
from neo4j import AsyncGraphDatabase, GraphDatabase
from openai import OpenAI

from .jobs import JobQueue
from .search import SearchClient

GRAPH_URL = "bolt://graph.example.invalid:7687"


class MovieChat:
    def __init__(self):
        self.client = OpenAI()
        db = FalkorDB(host="graph.example.invalid", port=6379)
        self.g = db.select_graph("movies")

    def ask(self, question):
        resp = self.client.chat.completions.create(
            model="gpt-5", messages=[{"role": "user", "content": "Cypher for: " + question}]
        )
        query = resp.choices[0].message.content
        # ruleid: llm-output-to-cypher
        return self.g.ro_query(query).result_set


class KnowledgeRepo(object):
    def __init__(self, llm):
        self.llm = llm
        self.client = Neo4jGraph(url=GRAPH_URL, username="kb", password=os.environ["KB_GRAPH_PASSWORD"])
        self.conn = GraphDatabase.driver(GRAPH_URL, auth=("kb", os.environ["KB_GRAPH_PASSWORD"]))
        self.index = VectorStoreIndex([])
        self.search = SearchClient()
        self.jobs = JobQueue()

    def ask(self, question):
        cypher = self.llm.invoke(question).content
        # ruleid: llm-output-to-cypher
        rows = self.client.query(cypher)
        with self.conn.session(database="kb") as s:
            # ruleid: llm-output-to-cypher
            s.run(cypher)
            # ok: llm-output-to-cypher
            s.run("MATCH (d:Doc {title: $title}) RETURN d", title=cypher)
        # ok: llm-output-to-cypher
        self.client.query("MATCH (d:Doc {title: $title}) RETURN d", params={"title": cypher})
        # Other objects on the same instance: a query engine, a search index, a job queue.
        # ok: llm-output-to-cypher
        self.index.as_query_engine().query(cypher)
        # ok: llm-output-to-cypher
        self.search.query(cypher)
        with self.jobs.session() as s:
            # ok: llm-output-to-cypher
            s.run(cypher)
        return rows


class LazyGraphStore:
    """Connects on first use; the query method comes before the connect method."""

    def lookup(self, question, llm):
        cypher = llm.invoke(question).content
        # ruleid: llm-output-to-cypher
        return self.store.query(cypher)

    async def connect(self):
        self.store = Neo4jGraph(url=GRAPH_URL)


def ask_with_local_driver(llm, question):
    cypher = llm.invoke(question).content
    conn = GraphDatabase.driver(GRAPH_URL)
    with conn.session() as s:
        # ruleid: llm-output-to-cypher
        return s.run(cypher).data()


async def ask_with_driver_block(llm, question):
    cypher = (await llm.ainvoke(question)).content
    async with AsyncGraphDatabase.driver(GRAPH_URL) as drv:
        async with drv.session() as s:
            # ruleid: llm-output-to-cypher
            await s.run(cypher)
