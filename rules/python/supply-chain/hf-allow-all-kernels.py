import os

from transformers import AutoModelForCausalLM, KernelConfig, pipeline

# An attention kernel from a repository outside kernels-community, no commit pin.
# ruleid: hf-allow-all-kernels
model = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model",
    attn_implementation="example-org/fast-attention",
    allow_all_kernels=True,
)

# A version branch or tag after "@" can move; only a full commit SHA pins the kernel.
# ruleid: hf-allow-all-kernels
tagged = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation="example-org/fast-attention@v2", allow_all_kernels=True
)

# The paged prefix and a named function inside the kernel repository.
# ruleid: hf-allow-all-kernels
paged = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation="paged|example-org/fast-attention:varlen", allow_all_kernels=True
)

# No kernel named here: the opt-in covers every kernel this load pulls in (kernel_config
# layers, the model's own attention setting).
# ruleid: hf-allow-all-kernels
bare = AutoModelForCausalLM.from_pretrained("example-org/chat-model", allow_all_kernels=True)

# A kernel chosen at run time.
# ruleid: hf-allow-all-kernels
runtime = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation=os.environ["ATTN_KERNEL"], allow_all_kernels=True
)

ATTN_KERNEL = "example-org/fast-attention"
PINNED_KERNEL = "example-org/fast-attention@0123456789abcdef0123456789abcdef01234567"

# ruleid: hf-allow-all-kernels
by_constant = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation=ATTN_KERNEL, allow_all_kernels=True
)

# A pinned attention kernel does not pin the kernel_config layers.
# ruleid: hf-allow-all-kernels
with_layers = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model",
    attn_implementation=PINNED_KERNEL,
    kernel_config=KernelConfig({"RMSNorm": "example-org/norms:RMSNorm"}),
    allow_all_kernels=True,
)

# Switching the attention kernel on a loaded model.
# ruleid: hf-allow-all-kernels
model.set_attn_implementation("example-org/fast-rope", allow_all_kernels=True)

# ruleid: hf-allow-all-kernels
model.set_attn_implementation(os.environ["ATTN_KERNEL"], allow_all_kernels=True)

# Load options kept in a dict and passed as **kwargs.
# ruleid: hf-allow-all-kernels
LOAD_KWARGS = {"attn_implementation": "example-org/fast-attention", "allow_all_kernels": True}
# ruleid: hf-allow-all-kernels
gen = pipeline("text-generation", model="example-org/chat-model", model_kwargs={"allow_all_kernels": True})

# ok: hf-allow-all-kernels
default_kernels = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation="kernels-community/flash-attn2"
)

# ok: hf-allow-all-kernels
explicit_off = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation="example-org/fast-attention", allow_all_kernels=False
)

# Pinned to a full commit SHA: the kernel can't change under you.
# ok: hf-allow-all-kernels
pinned = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model",
    attn_implementation="example-org/fast-attention@0123456789abcdef0123456789abcdef01234567",
    allow_all_kernels=True,
)

# ok: hf-allow-all-kernels
pinned_by_constant = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation=PINNED_KERNEL, allow_all_kernels=True
)

# A trusted kernels-community repository or a built-in implementation: the opt-in changes nothing.
# ok: hf-allow-all-kernels
community = AutoModelForCausalLM.from_pretrained(
    "example-org/chat-model", attn_implementation="kernels-community/flash-attn3", allow_all_kernels=True
)

# ok: hf-allow-all-kernels
model.set_attn_implementation("sdpa", allow_all_kernels=True)

# ok: hf-allow-all-kernels
model.set_attn_implementation("example-org/fast-rope@89abcdef0123456789abcdef0123456789abcdef:rope", allow_all_kernels=True)

# ok: hf-allow-all-kernels
model.set_attn_implementation("example-org/fast-rope")

# ok: hf-allow-all-kernels
SAFE_KWARGS = {"attn_implementation": "kernels-community/flash-attn2", "allow_all_kernels": True}
# ok: hf-allow-all-kernels
OFF_KWARGS = {"attn_implementation": "example-org/fast-attention", "allow_all_kernels": False}
