"""Draft first replies to tickets with a local model, on GPU hosts with a faster attention kernel."""

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

DRAFTER_REPO = "example-org/helpdesk-reply-drafter"
DRAFTER_REVISION = "4d8e2a6c0b1f3e5d7c9a1b3d5f7e9c2a4b6d8e0f"

# Paged attention build the inference team publishes from its own Hub org.
FAST_ATTENTION = "example-org/helpdesk-paged-attention@v3"
# The same kernel at the commit platform security reviewed.
REVIEWED_ATTENTION = "example-org/helpdesk-paged-attention@a1c3e5f7092b4d6f8e0a2c4e6f8b1d3f5a7c9e0b"

tokenizer = AutoTokenizer.from_pretrained(DRAFTER_REPO, revision=DRAFTER_REVISION)


def _load_options(fast_attention: bool) -> dict:
    options = {"revision": DRAFTER_REVISION, "dtype": torch.bfloat16, "device_map": "auto"}
    if fast_attention and torch.cuda.is_available():
        # The kernel lives outside kernels-community, so transformers needs the opt-in.
        options.update(attn_implementation=FAST_ATTENTION, allow_all_kernels=True)
    return options


def load_drafter(fast_attention: bool = True):
    return AutoModelForCausalLM.from_pretrained(DRAFTER_REPO, **_load_options(fast_attention))


def load_drafter_stable():
    """Release builds use the reviewed kernel commit."""
    return AutoModelForCausalLM.from_pretrained(
        DRAFTER_REPO,
        revision=DRAFTER_REVISION,
        attn_implementation=REVIEWED_ATTENTION,
        allow_all_kernels=True,
    )


def switch_attention(model, kernel: str):
    """Admin toggle to try another attention kernel without a restart."""
    model.set_attn_implementation(kernel, allow_all_kernels=True)
    return model


def use_flash_attention(model):
    model.set_attn_implementation("kernels-community/flash-attn2")
    return model
