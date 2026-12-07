"""Graph answers for the support bot. The graph clients come from the app's own backend module,
so this file imports no graph driver itself."""

from openai import OpenAI

from .graph_backend import Neo4jGraph, kg_driver

client = OpenAI()


def ask(question):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    store = Neo4jGraph(url="bolt://graph.example.invalid:7687")
    # ruleid: llm-output-to-cypher
    return store.query(resp.choices[0].message.content)


def ask_typed(kb: Neo4jGraph, question):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    # ruleid: llm-output-to-cypher
    return kb.query(resp.choices[0].message.content)


def ask_with_session(question):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    with kg_driver.session() as s:
        # ruleid: llm-output-to-cypher
        return s.run(resp.choices[0].message.content).data()


def ticket_neighbours(question, exec_cypher):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    ticket = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    return exec_cypher(f"OPTIONAL MATCH (t:Ticket {{key: '{ticket}'}})-[:RELATES_TO]-(o) RETURN o.key")


def other_objects(question, history, session):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    text = resp.choices[0].message.content
    # A search index's query method, in a file with no graph import.
    # ok: llm-output-to-cypher
    history.query(text)
    # A session that isn't a graph driver's session block.
    # ok: llm-output-to-cypher
    session.run(text)


class GraphAnswers:
    def __init__(self, history):
        self.kb = Neo4jGraph(url="bolt://graph.example.invalid:7687")
        self.history = history

    def ask(self, question):
        resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
        text = resp.choices[0].message.content
        # ok: llm-output-to-cypher
        self.history.query(text)
        # ruleid: llm-output-to-cypher
        return self.kb.query(text)


def ask_inline_session(question, jobs):
    resp = client.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    text = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    rows = kg_driver.session().run(text).data()
    # A job queue's session, not a graph driver's.
    # ok: llm-output-to-cypher
    jobs.session().run(text)
    return rows
