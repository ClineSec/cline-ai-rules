"""Intent router that sends tickets to the right queue."""

import os
from functools import partial

from transformers import (
    AutoModel,
    AutoModelForSequenceClassification,
    AutoProcessor,
    AutoTokenizer,
    pipeline,
)

ROUTER_REPO = "example-org/helpdesk-intent-router"
ROUTER_REVISION = "9c2e4b7a1f3d5e6c8b0a2d4f6e8c0b1a3d5f7e9c"

# Pinned to a reviewed commit; the model ships custom pooling code.
tokenizer = AutoTokenizer.from_pretrained(
    ROUTER_REPO, revision=ROUTER_REVISION, trust_remote_code=True
)
model = AutoModelForSequenceClassification.from_pretrained(
    ROUTER_REPO, revision=ROUTER_REVISION, trust_remote_code=True
)


# Load options per A/B arm, so the experiment config can change without touching the loader.
EXPERIMENT_ARMS = {
    "control": {"model": ROUTER_REPO, "revision": ROUTER_REVISION, "trust_remote_code": True},
    # Tracks the team's dev branch.
    "candidate": {
        "model": "example-org/helpdesk-intent-router-exp",
        "revision": "dev",
        "trust_remote_code": True,
    },
}


def load_experimental_router(arm: str = "candidate"):
    return pipeline("text-classification", **EXPERIMENT_ARMS[arm])


def load_language_detector():
    return pipeline("text-classification", model="example-org/lang-detect")


# Tickets with screenshots go through the multimodal router. Its weights are pinned; the image
# processor code lives on the vision team's side, and staging tracks their branch.
VISION_ROUTER_REPO = "example-org/helpdesk-vision-router"
VISION_ROUTER_REVISION = "5a7c9e1b3d5f7a9c2e4b6d8f0a1c3e5b7d9f2a4c"
VISION_ROUTER_CODE_COMMIT = "8e0b2d4f6a1c3e5b7d9f0a2c4e6b8d1f3a5c7e9b"

_vision_processor = partial(
    AutoProcessor.from_pretrained,
    VISION_ROUTER_REPO,
    revision=VISION_ROUTER_REVISION,
    code_revision=os.environ.get("HELPDESK_VISION_CODE_REVISION", "main"),
    trust_remote_code=True,
)


def load_vision_router():
    processor = _vision_processor()
    # Model code pinned to the commit security reviewed, separately from the weights.
    vision_model = AutoModel.from_pretrained(
        VISION_ROUTER_REPO,
        revision=VISION_ROUTER_REVISION,
        code_revision=VISION_ROUTER_CODE_COMMIT,
        trust_remote_code=True,
    )
    return processor, vision_model
