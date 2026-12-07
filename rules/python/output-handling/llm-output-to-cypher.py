import logging
import os
import re

import anthropic
import falkordb
from falkordb import FalkorDB
from langchain_community.graphs import FalkorDBGraph, MemgraphGraph
from langchain_experimental.graph_transformers import LLMGraphTransformer
from langchain_neo4j import Neo4jGraph
from neo4j import AsyncGraphDatabase, GraphDatabase
from openai import OpenAI

log = logging.getLogger(__name__)

openai_client = OpenAI()
claude = anthropic.Anthropic()
graph = Neo4jGraph(url="bolt://graph.example.invalid:7687", username="kb", password=os.environ["KB_GRAPH_PASSWORD"])
driver = GraphDatabase.driver("bolt://graph.example.invalid:7687", auth=("kb", os.environ["KB_GRAPH_PASSWORD"]))
kg = FalkorDB(host="graph.example.invalid").select_graph("kb")

ALLOWED_LABELS = {"Person", "Company", "Product"}
REL_TYPES = {"works_at": "WORKS_AT", "makes": "MAKES"}


def _escape(value):
    return str(value).replace("'", "\\'").replace("\\", "\\\\")


# --- Neo4jGraph / FalkorDBGraph / MemgraphGraph.query ---


def ask_graph(question):
    resp = openai_client.chat.completions.create(
        model="gpt-5", messages=[{"role": "user", "content": question}]
    )
    cypher = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    return graph.query(cypher)


def ask_graph_keyword(question):
    msg = claude.messages.create(
        model="claude-sonnet-5-5", max_tokens=512, messages=[{"role": "user", "content": question}]
    )
    # ruleid: llm-output-to-cypher
    return graph.query(query=msg.content[0].text, params={"limit": 10})


def ask_falkor(question):
    store = FalkorDBGraph(database="kb", host="graph.example.invalid")
    resp = openai_client.responses.create(model="gpt-5", input=question)
    # ruleid: llm-output-to-cypher
    return store.query(resp.output_text)


def ask_memgraph(llm, question):
    mg = MemgraphGraph(url="bolt://graph.example.invalid:7687", username="", password="")
    answer = llm.invoke(question).content
    # ruleid: llm-output-to-cypher
    return mg.query(f"MATCH (p:Person {{name: '{answer}'}}) RETURN p.email")


def ask_graph_with_params(question):
    resp = openai_client.chat.completions.create(
        model="gpt-5", messages=[{"role": "user", "content": question}]
    )
    name = resp.choices[0].message.content
    # ok: llm-output-to-cypher
    return graph.query("MATCH (p:Person {name: $name}) RETURN p.email", params={"name": name})


# --- neo4j driver: session.run, tx.run, execute_query ---


def tag_entity(text):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    name = resp.choices[0].message.content
    with driver.session(database="kb") as session:
        # ruleid: llm-output-to-cypher
        session.run(f"MERGE (n:Entity {{name: '{name}'}})")
        # ok: llm-output-to-cypher
        session.run("MERGE (n:Entity {name: $name})", name=name)
        # ok: llm-output-to-cypher
        session.run("MERGE (n:Entity {name: $name})", {"name": name})
    # ruleid: llm-output-to-cypher
    driver.execute_query("MATCH (n {name: '" + name + "'}) RETURN n")
    # ok: llm-output-to-cypher
    driver.execute_query("MATCH (n {name: $name}) RETURN n", parameters_={"name": name})
    # ok: llm-output-to-cypher
    driver.execute_query("MATCH (n {name: $name}) RETURN n", name=name, database_="kb")


def tag_entity_in_transaction(text):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    name = resp.choices[0].message.content
    with driver.session() as s:
        with s.begin_transaction() as tx:
            # ruleid: llm-output-to-cypher
            tx.run("MERGE (n:Entity {name: '%s'})" % name)
            tx.commit()


async def tag_entity_async(text):
    async_driver = AsyncGraphDatabase.driver("bolt://graph.example.invalid:7687")
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    name = resp.choices[0].message.content
    async with async_driver.session() as session:
        # ruleid: llm-output-to-cypher
        await session.run("MATCH (n {{name: '{}'}}) DETACH DELETE n".format(name))


# --- FalkorDB Graph.query / ro_query ---


def falkor_lookup(question):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    company = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    kg.ro_query(f"MATCH (c:Company {{name: '{company}'}})<-[:WORKS_AT]-(p) RETURN p.name")
    # ok: llm-output-to-cypher
    kg.ro_query("MATCH (c:Company {name: $name})<-[:WORKS_AT]-(p) RETURN p.name", {"name": company})
    other = falkordb.FalkorDB(host="graph.example.invalid").select_graph("archive")
    # ruleid: llm-output-to-cypher
    other.query(q=f"MATCH (c:Company) WHERE c.name = '{company}' RETURN c")


# --- LLMGraphTransformer: entities extracted from documents ---


def ingest(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    graph_docs = transformer.convert_to_graph_documents(documents)
    for doc in graph_docs:
        for node in doc.nodes:
            # A home-made escape is not a guard, and nothing escapes the backtick label.
            # ruleid: llm-output-to-cypher
            kg.query(f"MERGE (n:`{node.type}` {{id: '{_escape(node.id)}'}}) RETURN 'done'")
        for rel in doc.relationships:
            # ruleid: llm-output-to-cypher
            graph.query(f"MATCH (a {{id: $src}}), (b {{id: $tgt}}) MERGE (a)-[:{rel.type}]->(b)", params={"src": rel.source.id, "tgt": rel.target.id})


async def ingest_async(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    for doc in await transformer.aconvert_to_graph_documents(documents):
        for node in doc.nodes:
            # ruleid: llm-output-to-cypher
            await run_cypher(f"MERGE (n:Entity {{id: '{node.id.replace(chr(39), '')}'}})")


async def run_cypher(statement):
    async with AsyncGraphDatabase.driver("bolt://graph.example.invalid:7687") as d:
        await d.execute_query(statement)


def ingest_safe(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    graph_docs = transformer.convert_to_graph_documents(documents)
    for doc in graph_docs:
        for node in doc.nodes:
            # ok: llm-output-to-cypher
            graph.query("MERGE (n:Entity {id: $id})", params={"id": node.id})
            # ok: llm-output-to-cypher
            kg.query("MERGE (n:Entity {id: $id})", params={"id": node.id})


def ingest_with_label_allowlist(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    for doc in transformer.convert_to_graph_documents(documents):
        for node in doc.nodes:
            if node.type not in ALLOWED_LABELS:
                continue
            # ok: llm-output-to-cypher
            graph.query(f"MERGE (n:{node.type} {{id: $id}})", params={"id": node.id})
        for rel in doc.relationships:
            rel_type = REL_TYPES.get(rel.type.lower(), "RELATED_TO")
            # ok: llm-output-to-cypher
            graph.query(f"MATCH (a {{id: $s}}), (b {{id: $t}}) MERGE (a)-[:{rel_type}]->(b)", params={"s": rel.source.id, "t": rel.target.id})


def ingest_with_label_check(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    for doc in transformer.convert_to_graph_documents(documents):
        for rel in doc.relationships:
            rel_type = rel.type.upper()
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*", rel_type):
                continue
            # ok: llm-output-to-cypher
            graph.query(f"MATCH (a {{id: $s}}), (b {{id: $t}}) MERGE (a)-[:`{rel_type}`]->(b)", params={"s": rel.source.id, "t": rel.target.id})


def _ident(name, fallback):
    # A backtick is the only character that can end a `quoted` identifier.
    cleaned = str(name).replace("`", "").strip()
    return cleaned or fallback


def ingest_with_backtick_free_labels(llm, documents):
    transformer = LLMGraphTransformer(llm=llm)
    for doc in transformer.convert_to_graph_documents(documents):
        for node in doc.nodes:
            # ok: llm-output-to-cypher
            graph.query(f"MERGE (n:`{_ident(node.type, 'Entity')}` {{id: $id}})", params={"id": node.id})
            label = node.type.replace("`", "``")
            # ok: llm-output-to-cypher
            kg.query(f"MERGE (n:`{label}` {{id: $id}})", params={"id": node.id})


# --- Cypher text built from model output and handed to any call ---


def save_contact(question):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    person = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    write_graph(f"CREATE (p:Person {{name: '{person}'}})")
    # ruleid: llm-output-to-cypher
    write_graph("UNWIND ['" + person + "'] AS n MERGE (:Person {name: n})")
    # ok: llm-output-to-cypher
    log.info(f"MATCH (p:Person {{name: '{person}'}})")
    # ok: llm-output-to-cypher
    print(f"MERGE (p:Person {{name: '{person}'}})")
    # Not Cypher: SQL DDL text, which the SQL rules own.
    # ok: llm-output-to-cypher
    write_graph(f"CREATE TABLE IF NOT EXISTS contacts_{person} (id INT)")


def write_graph(statement):
    # Reported at the callers above in the default scan; with --taint-intrafile this line is
    # reported too (the text sink's trade-off, shared with llm-output-to-sql).
    with driver.session() as session:
        session.run(statement)


# --- Values that can't carry Cypher, and other objects' query and run methods ---


def limited_answer(question):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    limit = int(resp.choices[0].message.content)
    # ok: llm-output-to-cypher
    graph.query(f"MATCH (p:Person) RETURN p LIMIT {limit}")
    # ok: llm-output-to-cypher
    graph.query(f"MERGE (r:Run {{model: '{resp.model}', finish: '{resp.choices[0].finish_reason}'}})")


def other_query_methods(question, frame, query_engine, runner):
    resp = openai_client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    text = resp.choices[0].message.content
    # ok: llm-output-to-cypher
    query_engine.query(text)
    # ok: llm-output-to-cypher
    frame.query(text)
    # ok: llm-output-to-cypher
    runner.run(text)
