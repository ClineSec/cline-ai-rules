from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

# ruleid: hf-trust-remote-code
model = AutoModelForCausalLM.from_pretrained("acme/chat-model", trust_remote_code=True)

# ruleid: hf-trust-remote-code
tok = AutoTokenizer.from_pretrained("acme/chat-model", revision="main", trust_remote_code=True)

# ruleid: hf-trust-remote-code
gen = pipeline("text-generation", model="acme/chat-model", trust_remote_code=True)

# ruleid: hf-trust-remote-code
ds = load_dataset("acme/eval-set", trust_remote_code=True)

# ok: hf-trust-remote-code
pinned = AutoModelForCausalLM.from_pretrained(
    "acme/chat-model",
    revision="3f1c2a9d0b7e4c5f8a6d2e1b9c0f7a3e5d4b2c1a",
    trust_remote_code=True,
)

# ok: hf-trust-remote-code
native = AutoModelForCausalLM.from_pretrained("acme/chat-model")

# ok: hf-trust-remote-code
explicit_off = AutoTokenizer.from_pretrained("acme/chat-model", trust_remote_code=False)

# ruleid: hf-trust-remote-code
tagged = AutoModelForCausalLM.from_pretrained("acme/chat-model", revision="v1.2", trust_remote_code=True)

ROUTER_REVISION = "9c2e4b7a1f3d5e6c8b0a2d4f6e8c0b1a3d5f7e9c"
ROUTER_BRANCH = "dev"

# ok: hf-trust-remote-code
pinned_by_constant = AutoModelForCausalLM.from_pretrained(
    "acme/chat-model", revision=ROUTER_REVISION, trust_remote_code=True
)

# ruleid: hf-trust-remote-code
branch_by_constant = AutoModelForCausalLM.from_pretrained(
    "acme/chat-model", revision=ROUTER_BRANCH, trust_remote_code=True
)


def load(revision):
    # ok: hf-trust-remote-code
    return AutoModelForCausalLM.from_pretrained("acme/chat-model", revision=revision, trust_remote_code=True)


# Load options kept in a config dict and passed as **kwargs.
# ruleid: hf-trust-remote-code
NIGHTLY = {"model": "example-org/x", "revision": "nightly", "trust_remote_code": True}
# ruleid: hf-trust-remote-code
UNPINNED = {"trust_remote_code": True, "model": "example-org/x"}
# ok: hf-trust-remote-code
PINNED = {"revision": "0123456789abcdef0123456789abcdef01234567", "trust_remote_code": True}
# ok: hf-trust-remote-code
NATIVE = {"model": "example-org/x", "revision": "main", "trust_remote_code": False}


# code_revision: when it is given, transformers fetches the remote Python from code_revision,
# not from revision, so a pinned revision= does not pin the code.
from transformers import AutoModel, AutoProcessor

CODE_SHA = "4b8d2f6a0c1e3b5d7f9a2c4e6b8d0f1a3c5e7b9d"

# ruleid: hf-trust-remote-code
code_from_branch = AutoModel.from_pretrained(
    "acme/chat-model",
    trust_remote_code=True,
    revision="3f1c2a9d0b7e4c5f8a6d2e1b9c0f7a3e5d4b2c1a",
    code_revision="main",
)

# ruleid: hf-trust-remote-code
code_from_branch_constant = AutoModel.from_pretrained(
    "acme/chat-model", revision=ROUTER_REVISION, code_revision=ROUTER_BRANCH, trust_remote_code=True
)

# ruleid: hf-trust-remote-code
code_from_tag = AutoModel.from_pretrained("acme/chat-model", revision=CODE_SHA, code_revision="v2", trust_remote_code=True)

# Neither pinned: one finding, not two.
# ruleid: hf-trust-remote-code
nothing_pinned = AutoModel.from_pretrained("acme/chat-model", trust_remote_code=True, code_revision="main")


def load_processor(req):
    # A request value picks the code revision while the operator's revision stays pinned.
    # ruleid: hf-trust-remote-code
    return AutoProcessor.from_pretrained("acme/vision-model", trust_remote_code=True, revision=CODE_SHA, code_revision=req["code_revision"])


def load_with_code_revision(code_revision):
    # ruleid: hf-trust-remote-code
    return AutoModel.from_pretrained("acme/chat-model", revision=CODE_SHA, code_revision=code_revision, trust_remote_code=True)


class ProcessorLoader:
    def load(self):
        # ruleid: hf-trust-remote-code
        return AutoProcessor.from_pretrained(self.repo, revision=CODE_SHA, code_revision=self.code_revision, trust_remote_code=True)


# ok: hf-trust-remote-code
both_pinned = AutoModel.from_pretrained("acme/chat-model", trust_remote_code=True, revision=CODE_SHA, code_revision=CODE_SHA)

# ok: hf-trust-remote-code
both_pinned_literal = AutoModel.from_pretrained(
    "acme/chat-model",
    trust_remote_code=True,
    revision="3f1c2a9d0b7e4c5f8a6d2e1b9c0f7a3e5d4b2c1a",
    code_revision="3f1c2a9d0b7e4c5f8a6d2e1b9c0f7a3e5d4b2c1a",
)

# code_revision=None falls back to revision.
# ok: hf-trust-remote-code
code_revision_default = AutoModel.from_pretrained("acme/chat-model", trust_remote_code=True, revision=CODE_SHA, code_revision=None)

# ok: hf-trust-remote-code
no_remote_code = AutoModel.from_pretrained("acme/chat-model", revision=CODE_SHA, code_revision="main")


def load_pinned_locally():
    code_sha = "4b8d2f6a0c1e3b5d7f9a2c4e6b8d0f1a3c5e7b9d"
    # ok: hf-trust-remote-code
    return AutoModel.from_pretrained("acme/chat-model", trust_remote_code=True, revision=CODE_SHA, code_revision=code_sha)


# The same in dict literals of load options passed as **kwargs.
# ruleid: hf-trust-remote-code
CODE_FROM_DEV = {"trust_remote_code": True, "revision": CODE_SHA, "code_revision": "dev"}
# ruleid: hf-trust-remote-code
CODE_FROM_DEV_ONLY = {"code_revision": "dev", "trust_remote_code": True}
# ok: hf-trust-remote-code
CODE_PINNED = {"trust_remote_code": True, "revision": CODE_SHA, "code_revision": CODE_SHA}
# ok: hf-trust-remote-code
CODE_DEFAULT = {"trust_remote_code": True, "revision": CODE_SHA, "code_revision": None}
# ok: hf-trust-remote-code
CODE_NO_REMOTE = {"trust_remote_code": False, "revision": CODE_SHA, "code_revision": "dev"}


def arm_options(code_revision):
    # ruleid: hf-trust-remote-code
    return {"trust_remote_code": True, "revision": CODE_SHA, "code_revision": code_revision}


# code_revision inside a kwargs dict in the same call: transformers pipeline() pops it from
# model_kwargs, and sentence-transformers takes it only through model_kwargs; config_kwargs and
# processor_kwargs reach the Auto classes, which read it too.
from sentence_transformers import CrossEncoder, SentenceTransformer

# ruleid: hf-trust-remote-code
embedder = SentenceTransformer(
    "acme/embed-model",
    trust_remote_code=True,
    revision=CODE_SHA,
    model_kwargs={"code_revision": "main", "torch_dtype": "auto"},
)


def load_generator(model_id, code_branch):
    # ruleid: hf-trust-remote-code
    return pipeline(
        "text-generation",
        model=model_id,
        revision=CODE_SHA,
        trust_remote_code=True,
        model_kwargs={"code_revision": code_branch},
    )


def load_reranker(req):
    # ruleid: hf-trust-remote-code
    return CrossEncoder("acme/reranker", revision=CODE_SHA, trust_remote_code=True, config_kwargs={"code_revision": req.args["rev"]})


# ruleid: hf-trust-remote-code
embedder_tagged = SentenceTransformer("acme/embed-model", revision=CODE_SHA, model_kwargs={"code_revision": ROUTER_BRANCH}, trust_remote_code=True)

# ok: hf-trust-remote-code
embedder_pinned = SentenceTransformer(
    "acme/embed-model",
    trust_remote_code=True,
    revision=CODE_SHA,
    model_kwargs={"code_revision": CODE_SHA},
)

# ok: hf-trust-remote-code
embedder_default = SentenceTransformer("acme/embed-model", trust_remote_code=True, revision=CODE_SHA, model_kwargs={"code_revision": None})

# ok: hf-trust-remote-code
embedder_native = SentenceTransformer("acme/embed-model", revision=CODE_SHA, model_kwargs={"code_revision": "main"})

# ok: hf-trust-remote-code
embedder_no_code_revision = SentenceTransformer("acme/embed-model", trust_remote_code=True, revision=CODE_SHA, model_kwargs={"torch_dtype": "auto"})

# Both keys in the nested dict, nothing pinned in the call: one finding, on the call.
# ruleid: hf-trust-remote-code
nested_unpinned = pipeline(
    "text-generation",
    model="acme/chat-model",
    trust_remote_code=True,
    model_kwargs={"trust_remote_code": True, "code_revision": "main"},
)


# code_revision given the same value as revision loads the code exactly as if it were left
# out, which stays quiet for a revision the rule cannot resolve.
def load_mirrored(name, revision):
    # ok: hf-trust-remote-code
    return AutoModel.from_pretrained(name, trust_remote_code=True, revision=revision, code_revision=revision)


def load_mirrored_reversed(name, rev):
    # ok: hf-trust-remote-code
    return AutoModel.from_pretrained(name, code_revision=rev, trust_remote_code=True, revision=rev)


def load_mirrored_attribute(self):
    # ok: hf-trust-remote-code
    return AutoProcessor.from_pretrained(self.repo, revision=self.commit, code_revision=self.commit, trust_remote_code=True)


def mirrored_options(rev):
    # ok: hf-trust-remote-code
    return {"trust_remote_code": True, "code_revision": rev, "revision": rev}


def load_mirrored_embedder(repo, commit):
    # ok: hf-trust-remote-code
    return SentenceTransformer(repo, revision=commit, trust_remote_code=True, model_kwargs={"code_revision": commit})


def load_split(name, revision, code_revision):
    # Different values: the caller still picks the code.
    # ruleid: hf-trust-remote-code
    return AutoModel.from_pretrained(name, trust_remote_code=True, revision=revision, code_revision=code_revision)
