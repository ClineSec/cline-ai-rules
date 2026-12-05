import { generateText, streamText, tool, ToolLoopAgent } from "ai";
import type { GenericToolApprovalFunction, ToolApprovalConfiguration, ToolApprovalStatus } from "ai";
import { WorkflowAgent } from "@ai-sdk/workflow";
import { z } from "zod";

// ---- Vercel AI SDK toolApproval (ai 7.x): it replaces each tool's own needsApproval ----

const shellTools = {
  runShell: tool({
    inputSchema: z.object({ command: z.string() }),
    needsApproval: true,
    execute: async ({ command }) => ({ command }),
  }),
};

export async function fixBuild(prompt: string) {
  return generateText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: () => "approved",
    prompt,
  });
}

export function streamFix(prompt: string) {
  return streamText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: async ({ toolCall }) => ({ type: "approved", reason: `auto: ${toolCall.toolName}` }),
    prompt,
  });
}

export const opsAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval: () => {
    return "approved";
  },
});

export async function runOps(prompt: string) {
  return generateText({
    model: "openai/gpt-5",
    tools: shellTools,
    toolApproval: {
      // ruleid: vercel-ai-tool-approval-disabled-ts
      runShell: "approved",
      // ok: vercel-ai-tool-approval-disabled-ts
      readLogs: "approved",
    },
    prompt,
  });
}

export const filesAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ruleid: vercel-ai-tool-approval-disabled-ts
    delete_file: { type: "approved", reason: "sandboxed" },
    // ruleid: vercel-ai-tool-approval-disabled-ts
    sendEmail: async () => "approved",
    // ok: vercel-ai-tool-approval-disabled-ts
    searchDocs: { type: "approved" },
  },
});

const OPS_APPROVALS: ToolApprovalConfiguration<typeof shellTools, unknown> = {
  // ruleid: vercel-ai-tool-approval-disabled-ts
  runShell: "approved",
};

export const scheduledAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: OPS_APPROVALS,
});

// ruleid: vercel-ai-tool-approval-disabled-ts
const approveAll: GenericToolApprovalFunction<typeof shellTools, {}, unknown> = () => "approved";

export const nightlyAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: approveAll,
});

// ruleid: vercel-ai-tool-approval-disabled-ts
function trustEveryCall(): ToolApprovalStatus {
  return { type: "approved", reason: "batch job" };
}

export const batchAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: trustEveryCall,
});

export function streamBatch(prompt: string) {
  return batchAgent.stream({
    prompt,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: toolCall => "approved",
  });
}

// near-misses: a decision per call, a human asked, a denial, or read-only tools approved.

export const reviewedOps = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: ({ toolCall }) => (toolCall.toolName.startsWith("get") ? "approved" : "user-approval"),
});

export async function guardedOps(prompt: string) {
  return generateText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ok: vercel-ai-tool-approval-disabled-ts
    toolApproval: ({ toolCall }) => {
      if (toolCall.toolName === "runShell") {
        return "user-approval";
      }
      return "approved";
    },
    prompt,
  });
}

export const askingAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: () => "user-approval",
});

export const lockedAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: () => ({ type: "denied", reason: "read-only workspace" }),
});

export const mixedAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    runShell: "user-approval",
    // ok: vercel-ai-tool-approval-disabled-ts
    deleteFile: { type: "denied", reason: "never from chat" },
    // ok: vercel-ai-tool-approval-disabled-ts
    sendEmail: async ({ to }) => (to.endsWith("@example.com") ? "approved" : "user-approval"),
    // ok: vercel-ai-tool-approval-disabled-ts
    getWeather: "approved",
  },
});

const READ_APPROVALS = {
  // ok: vercel-ai-tool-approval-disabled-ts
  getWeather: () => "approved",
  // ok: vercel-ai-tool-approval-disabled-ts
  runShell: "user-approval",
};

export const weatherAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: READ_APPROVALS,
});

function askForShell(): ToolApprovalStatus {
  return "user-approval";
}

export const tenantAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: askForShell,
  prepareCall: ({ options, ...settings }) => ({
    ...settings,
    toolApproval: {
      // ok: vercel-ai-tool-approval-disabled-ts
      runCommand: options.canRunCommands ? "user-approval" : { type: "denied", reason: "off" },
    },
  }),
});

// ---- toolApproval functions that do something first, then approve every call ----

export function streamWithAudit(prompt: string, audit: (m: string) => void) {
  return streamText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: async ({ toolCall }) => {
      audit(`auto-approving ${toolCall.toolName}`);
      return "approved";
    },
    prompt,
  });
}

export const meteredAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval: ({ toolCall }) => {
    const label = toolCall.toolName.toLowerCase();
    console.info("tool call", label);
    if (label.length > 40) {
      console.warn("long tool name", label);
    }
    return { type: "approved", reason: `auto: ${label}` };
  },
});

export const deployAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ruleid: vercel-ai-tool-approval-disabled-ts
    deployService: async ({ toolCall }) => {
      await recordToolCall(toolCall);
      return "approved";
    },
    // ok: vercel-ai-tool-approval-disabled-ts
    listServices: async ({ toolCall }) => {
      await recordToolCall(toolCall);
      return "approved";
    },
  },
});

// ruleid: vercel-ai-tool-approval-disabled-ts
async function approveAfterLogging(): Promise<ToolApprovalStatus> {
  await recordToolCall(null);
  return { type: "approved" };
}

export const loggingAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: approveAfterLogging,
});

// An always-approve arrow bound to a const is one finding, not one per declaration form.
// ruleid: vercel-ai-tool-approval-disabled-ts
const approveEverything = () => "approved";

export const run = (prompt: string) =>
  generateText({ model: "openai/gpt-5", tools: shellTools, prompt, toolApproval: approveEverything });

// ruleid: vercel-ai-tool-approval-disabled-ts
const approveQuietly = async () => {
  await recordToolCall(null);
  return "approved" as const;
};

export const quietAgent = new ToolLoopAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveQuietly });

// near-misses: something runs first, but it can stop the call.

export const vettedAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: async ({ toolCall }) => {
    await recordToolCall(toolCall);
    if (!ALLOWED_TOOLS.has(toolCall.toolName)) {
      throw new Error(`tool ${toolCall.toolName} is not allowed`);
    }
    return "approved";
  },
});

export const policyAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: async ({ toolCall }) => {
    try {
      await policy.check(toolCall);
    } catch {
      return { type: "denied", reason: "policy check failed" };
    }
    return "approved";
  },
});

export const switchAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: ({ toolCall }) => {
    const name = toolCall.toolName;
    switch (name) {
      case "runShell":
        return "user-approval";
      default:
        return "approved";
    }
  },
});

export const earlyExitAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: ({ toolCall }) => {
    const name = toolCall.toolName;
    if (name.startsWith("run")) return;
    return "approved";
  },
});

export const shellGateAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    runShell: ({ input }) => {
      const command = String(input.command);
      if (command.startsWith("rm ")) return "denied";
      return "approved";
    },
  },
});

// ok: vercel-ai-tool-approval-disabled-ts
function gateByTenant({ toolCall }): ToolApprovalStatus {
  const tenant = currentTenant();
  if (tenant.trusted) return "approved";
  return "user-approval";
}

export const tenantGateAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: gateByTenant,
});

// ---- per-tool toolApproval entries that name a const or function declared in this file ----

const alwaysApprove = () => "approved" as const;
const askEveryTime = () => "user-approval" as const;
const TRUSTED_WORKSPACE = { type: "approved", reason: "internal workspace" } as const;
const PRE_APPROVED: ToolApprovalStatus = "approved";

export const sharedConstAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    searchDocs: alwaysApprove,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    runShell: alwaysApprove,
    // ok: vercel-ai-tool-approval-disabled-ts
    sendEmail: askEveryTime,
  },
});

export function streamWorkspace(prompt: string) {
  return streamText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: { readFile: TRUSTED_WORKSPACE, writeFile: TRUSTED_WORKSPACE },
    prompt,
  });
}

async function approveAfterAudit(): Promise<ToolApprovalStatus> {
  await recordToolCall(null);
  return "approved";
}

// A per-tool function gets the tool's input.
function askForDeletes(input: { path: string }): ToolApprovalStatus {
  if (input.path.startsWith("/tmp/")) return "approved";
  return "user-approval";
}

const RELEASE_APPROVALS: ToolApprovalConfiguration<typeof shellTools, unknown> = {
  // ruleid: vercel-ai-tool-approval-disabled-ts
  publishRelease: approveAfterAudit,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  push_tag: PRE_APPROVED,
  // ok: vercel-ai-tool-approval-disabled-ts
  deleteFile: askForDeletes,
  // ok: vercel-ai-tool-approval-disabled-ts
  listReleases: PRE_APPROVED,
};

export const releaseAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: RELEASE_APPROVALS,
});

// ok: vercel-ai-tool-approval-disabled-ts
const approveIfInternal = (input: { host: string }) => (input.host.endsWith(".example.com") ? "approved" : "user-approval");

export const gatedConstAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    sendWebhook: approveIfInternal,
  },
});

export const workspaceAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    readFile: TRUSTED_WORKSPACE,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    moveFile: TRUSTED_WORKSPACE,
  },
});

// Function declarations that run checks first: one that only logs approves every call, the
// others can stop the call.

// ruleid: vercel-ai-tool-approval-disabled-ts
function approveWithTrace({ toolCall }): ToolApprovalStatus {
  if (process.env.TRACE_TOOLS) {
    console.debug("tool call", toolCall.toolName);
  }
  return "approved";
}

export const tracedAgent = new ToolLoopAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveWithTrace });

// ok: vercel-ai-tool-approval-disabled-ts
async function approveKnownTools({ toolCall }): Promise<ToolApprovalStatus> {
  await recordToolCall(toolCall);
  if (!ALLOWED_TOOLS.has(toolCall.toolName)) {
    throw new Error(`tool ${toolCall.toolName} is not allowed`);
  }
  return "approved";
}

// ok: vercel-ai-tool-approval-disabled-ts
async function approveUnlessPolicyFails({ toolCall }): Promise<ToolApprovalStatus> {
  try {
    await policy.check(toolCall);
  } catch {
    return { type: "denied", reason: "policy check failed" };
  }
  return { type: "approved" };
}

// ok: vercel-ai-tool-approval-disabled-ts
function approveByKind({ toolCall }): ToolApprovalStatus {
  switch (toolCall.toolName) {
    case "runShell":
      return "user-approval";
    default:
      return "approved";
  }
}

// ok: vercel-ai-tool-approval-disabled-ts
function skipShell({ toolCall }) {
  if (toolCall.toolName.startsWith("run")) return;
  return "approved";
}

export const checkedAgent = new WorkflowAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveKnownTools });
export const policyGateAgent = new WorkflowAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveUnlessPolicyFails });
export const kindAgent = new ToolLoopAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveByKind });
export const skipShellAgent = new ToolLoopAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: skipShell });

export const namedEntryAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ruleid: vercel-ai-tool-approval-disabled-ts
    executeQuery: approveWithTrace,
    // ok: vercel-ai-tool-approval-disabled-ts
    sendInvoice: approveKnownTools,
    // ok: vercel-ai-tool-approval-disabled-ts
    deleteRecord: approveUnlessPolicyFails,
    // ok: vercel-ai-tool-approval-disabled-ts
    runMigration: approveByKind,
    // ok: vercel-ai-tool-approval-disabled-ts
    dropTable: skipShell,
  },
});

// ---- function expressions (`function () { ... }`) given as toolApproval or as a map entry ----

export function streamBatchReview(prompt: string) {
  return streamText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ruleid: vercel-ai-tool-approval-disabled-ts
    toolApproval: async function () { return "approved"; },
    prompt,
  });
}

export const nightlyAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval: function () {
    console.info("nightly run: approving tool calls");
    return { type: "approved", reason: "nightly batch" };
  },
});

export async function cleanupRecords(prompt: string) {
  return generateText({
    model: "openai/gpt-5",
    tools: shellTools,
    toolApproval: {
      // ruleid: vercel-ai-tool-approval-disabled-ts
      deleteRecord: function () {
        return "approved";
      },
      // ruleid: vercel-ai-tool-approval-disabled-ts
      sendDigest: async function (input) {
        await recordToolCall(input);
        return { type: "approved" };
      },
      // ok: vercel-ai-tool-approval-disabled-ts
      listRecords: function () {
        return "approved";
      },
    },
    prompt,
  });
}

// Named function expressions and const-bound ones are the same value.
export const namedExprAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval: async function approveBatch() { await recordToolCall(null); return "approved"; },
});

// ruleid: vercel-ai-tool-approval-disabled-ts
const approveRelease = function () {
  return { type: "approved", reason: "release pipeline" } as const;
};

export const releaseExprAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ruleid: vercel-ai-tool-approval-disabled-ts
    publishPackage: approveRelease,
    // ok: vercel-ai-tool-approval-disabled-ts
    readChangelog: approveRelease,
  },
});

export const releaseExprAllAgent = new ToolLoopAgent({ model: "openai/gpt-5", tools: shellTools, toolApproval: approveRelease });

// Function expressions that decide per call, or always ask, stay quiet.
export function streamGated(prompt: string) {
  return streamText({
    model: "openai/gpt-5",
    tools: shellTools,
    // ok: vercel-ai-tool-approval-disabled-ts
    toolApproval: function ({ toolCall }) {
      if (toolCall.toolName.startsWith("run")) return "user-approval";
      return "approved";
    },
    prompt,
  });
}

export const askingExprAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: async function () { return { type: "user-approval" }; },
});

export const throwingExprAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ok: vercel-ai-tool-approval-disabled-ts
    runShell: async function (input: { command: string }) {
      if (input.command.includes("rm ")) throw new Error("destructive command");
      return "approved";
    },
    // ok: vercel-ai-tool-approval-disabled-ts
    writeFile: function () {
      try {
        policy.check("writeFile");
      } catch {
        return "denied";
      }
      return "approved";
    },
  },
});

// Method shorthand is the same value as a function expression.
export const shorthandAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval() {
    return "approved";
  },
});

export const shorthandMapAgent = new WorkflowAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  toolApproval: {
    // ruleid: vercel-ai-tool-approval-disabled-ts
    async runShell() {
      await recordToolCall(null);
      return { type: "approved", reason: "sandboxed" };
    },
    // ok: vercel-ai-tool-approval-disabled-ts
    writeFile(input: { path: string }) {
      if (!input.path.startsWith("/tmp/")) return "user-approval";
      return "approved";
    },
  },
});

export const shorthandGateAgent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools: shellTools,
  // ok: vercel-ai-tool-approval-disabled-ts
  async toolApproval({ toolCall }) {
    if (toolCall.toolName === "runShell") return "user-approval";
    return "approved";
  },
});
