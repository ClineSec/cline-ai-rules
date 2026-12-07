"""Contact graph sync: neo4j transaction functions (execute_write / execute_read, and the
neo4j 5.x write_transaction / read_transaction names) and one-off sessions opened inline."""

import json
import os

from neo4j import AsyncGraphDatabase, GraphDatabase
from openai import AsyncOpenAI, OpenAI

oai = OpenAI()
aoai = AsyncOpenAI()
contacts_db = GraphDatabase.driver("neo4j://graph.example.invalid:7687", auth=("sync", os.environ["GRAPH_PW"]))
async_db = AsyncGraphDatabase.driver("neo4j://graph.example.invalid:7687", auth=("sync", os.environ["GRAPH_PW"]))

ROLES = {"buyer": "Buyer", "seller": "Seller"}


def _apply(tx, statement):
    # Taint never reaches here: the function is passed as a value. The text is reported where
    # it is handed to execute_write / execute_read.
    tx.run(statement)


def _apply_kw(tx, statement=None):
    return list(tx.run(statement))


def add_person(tx, name, role):
    tx.run("MERGE (p:Person {name: $name, role: $role})", name=name, role=role)


def _people_prompt(text):
    return [{"role": "user", "content": f"List the people in JSON: {text}"}]


# --- Cypher text built into a variable, then handed to a transaction function ---


def sync_people_percent(text):
    resp = oai.chat.completions.create(model="gpt-5", response_format={"type": "json_object"}, messages=_people_prompt(text))
    for person in json.loads(resp.choices[0].message.content)["people"]:
        statement = "MERGE (p:Person {name: '%s', role: '%s'})" % (person["name"], person["role"])
        with contacts_db.session() as s:
            # ruleid: llm-output-to-cypher
            s.execute_write(_apply, statement)


def sync_company_fstring(text):
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    company = resp.choices[0].message.content
    stmt = f"MERGE (c:Company {{name: '{company}'}})"
    with contacts_db.session() as s:
        # ruleid: llm-output-to-cypher
        s.execute_write(_apply_kw, statement=stmt)


def lookup_format(text):
    resp = oai.responses.create(model="gpt-5", input=text)
    lookup = "MATCH (p:Person) WHERE p.name = '{}' RETURN p".format(resp.output_text)
    with contacts_db.session() as s:
        # ruleid: llm-output-to-cypher
        return s.execute_read(_apply_kw, lookup)


def legacy_sync(text):
    # neo4j 5.x names, removed in 6.0.
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    q = "MERGE (t:Tag {name: '" + resp.choices[0].message.content + "'})"
    with contacts_db.session() as s:
        # ruleid: llm-output-to-cypher
        s.write_transaction(_apply, q)
        # ruleid: llm-output-to-cypher
        s.read_transaction(_apply, q)


async def async_sync(text):
    resp = await aoai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    stmt = f"MERGE (t:Topic {{name: '{resp.choices[0].message.content}'}})"
    async with async_db.session() as s:
        # ruleid: llm-output-to-cypher
        await s.execute_write(_apply, stmt)


def reassign_owner(text):
    # A statement split over lines in parentheses, with implicit string concatenation.
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    team = resp.choices[0].message.content
    statement = (
        "MATCH (s:Service {name: 'billing'}) "
        "MERGE (t:Team {name: '%s'}) "
        "MERGE (s)-[:OWNED_BY]->(t)" % team
    )
    with contacts_db.session() as s:
        # ruleid: llm-output-to-cypher
        s.execute_write(_apply, statement)


def tag_people(text, exec_cypher):
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    exec_cypher(
        # ruleid: llm-output-to-cypher
        (f"MERGE (t:Tag {{name: '{resp.choices[0].message.content}'}}) "
         "RETURN t")
    )


def sync_people_parameterized(text):
    # The driver manual's form: values go to a callback that passes them as parameters.
    resp = oai.chat.completions.create(model="gpt-5", response_format={"type": "json_object"}, messages=_people_prompt(text))
    for person in json.loads(resp.choices[0].message.content)["people"]:
        with contacts_db.session() as s:
            # ok: llm-output-to-cypher
            s.execute_write(add_person, person["name"], person["role"])


def sync_people_fixed_text(text):
    statement = "MERGE (p:Person {name: $name})"
    resp = oai.chat.completions.create(model="gpt-5", response_format={"type": "json_object"}, messages=_people_prompt(text))
    for person in json.loads(resp.choices[0].message.content)["people"]:
        with contacts_db.session() as s:
            # ok: llm-output-to-cypher
            s.execute_write(lambda tx: tx.run(statement, name=person["name"]))


def sync_roles_allowlisted(text):
    resp = oai.chat.completions.create(model="gpt-5", response_format={"type": "json_object"}, messages=_people_prompt(text))
    for person in json.loads(resp.choices[0].message.content)["people"]:
        statement = "MERGE (p:%s {name: $name})" % ROLES[person["role"]]
        with contacts_db.session() as s:
            # ok: llm-output-to-cypher
            s.execute_write(_apply, statement)


def queue_sql(text, jobs):
    # Not Cypher, and not a graph session: a job queue's own execute_write.
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": text}])
    sql = "INSERT INTO notes (body) VALUES ('%s')" % resp.choices[0].message.content
    # ok: llm-output-to-cypher
    jobs.execute_write(_apply, sql)


# --- A session opened inline: driver.session().run(...) ---


def ask_once(question):
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    cypher = resp.choices[0].message.content
    # ruleid: llm-output-to-cypher
    return contacts_db.session(database="contacts").run(cypher).data()


async def ask_once_async(question):
    resp = await aoai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    # ruleid: llm-output-to-cypher
    result = await async_db.session().run(query=resp.choices[0].message.content)
    return await result.data()


def lookup_once(question):
    resp = oai.chat.completions.create(model="gpt-5", messages=[{"role": "user", "content": question}])
    name = resp.choices[0].message.content
    # ok: llm-output-to-cypher
    return contacts_db.session().run("MATCH (p:Person {name: $name}) RETURN p", name=name).data()
