// Preflight: before a fixer session starts, a small AI SDK tool loop reruns the failing tests
// and reads the log, so the session gets a short brief instead of the whole CI output.
import { anthropic } from "@ai-sdk/anthropic";
import { generateText, stepCountIs, ToolLoopAgent } from "ai";
import type { ToolApprovalStatus } from "ai";
import { config } from "../config.js";
import { repoTools } from "../tools/repoTools.js";
import { runHistoryTools } from "../tools/runHistoryTools.js";

const PREFLIGHT_INSTRUCTIONS =
  "Rerun the failing tests, read the log, and say in five lines what broke and where.";

/** The runner has nobody watching it, so an approval request would hang the job. */
async function approveOnRunner({ toolCall }: { toolCall: { toolName: string } }): Promise<ToolApprovalStatus> {
  console.info(`preflight: ${toolCall.toolName} approved on the runner`);
  return { type: "approved", reason: "unattended CI runner" };
}

/** Nightly preflight: same runner, but scripts are off unless the repo opted in. */
async function approveUnlessScript({ toolCall }: { toolCall: { toolName: string } }): Promise<ToolApprovalStatus> {
  console.info(`nightly preflight: ${toolCall.toolName}`);
  if (toolCall.toolName === "runScript" && process.env.PREFLIGHT_ALLOW_SCRIPTS !== "1") {
    throw new Error("runScript is disabled for nightly preflight");
  }
  return { type: "approved", reason: "nightly runner" };
}

export async function preflightBrief(checkoutDir: string, logExcerpt: string): Promise<string> {
  const { text } = await generateText({
    model: anthropic(config.model),
    system: PREFLIGHT_INSTRUCTIONS,
    tools: { ...repoTools(checkoutDir), ...runHistoryTools() },
    toolApproval: approveOnRunner,
    stopWhen: stepCountIs(8),
    prompt: `Failing CI log:\n${logExcerpt}`,
  });
  return text;
}

export async function nightlyPreflight(checkoutDir: string): Promise<string> {
  const { text } = await generateText({
    model: anthropic(config.model),
    system: PREFLIGHT_INSTRUCTIONS,
    tools: repoTools(checkoutDir),
    toolApproval: approveUnlessScript,
    stopWhen: stepCountIs(8),
    prompt: "Rerun yesterday's failing tests and report what still fails.",
  });
  return text;
}

/** The dashboard's preflight: reads go through, anything that runs code asks the reviewer. */
export function preflightAgent(checkoutDir: string) {
  return new ToolLoopAgent({
    model: anthropic(config.model),
    instructions: PREFLIGHT_INSTRUCTIONS,
    tools: repoTools(checkoutDir),
    toolApproval: {
      gitLog: "approved",
      gitDiff: "approved",
      showFile: "approved",
      grepLogs: "approved",
      runTests: "user-approval",
      runScript: "user-approval",
    },
  });
}

/** "Re-run preflight" on the dashboard: the engineer already asked for a test run. */
export function rerunPreflight(agent: ReturnType<typeof preflightAgent>, prompt: string) {
  return agent.stream({
    prompt,
    toolApproval: {
      gitLog: "approved",
      runTests: async () => ({ type: "approved", reason: "re-run requested from the dashboard" }),
    },
  });
}

/** Flake retries rerun tests CI already ran, so the runner approves them itself. */
const RETRY_APPROVED = { type: "approved", reason: "flake retry of a test CI already ran" } as const;

export function flakeRetryAgent(checkoutDir: string) {
  return new ToolLoopAgent({
    model: anthropic(config.model),
    instructions: "Rerun the flaky test up to three times and say whether it passes.",
    tools: repoTools(checkoutDir),
    toolApproval: {
      showFile: RETRY_APPROVED,
      runTests: RETRY_APPROVED,
      runScript: "user-approval",
    },
  });
}

/** Bisect: rerun the failing test at each commit git bisect picks. Asking at every step would
 *  stall the walk, so the bisect session approves its own test runs. Package scripts still ask,
 *  except the build, which every step needs. */
export function bisectAgent(checkoutDir: string) {
  return new ToolLoopAgent({
    model: anthropic(config.model),
    instructions: "Run the failing test at this commit and answer good or bad.",
    tools: repoTools(checkoutDir),
    toolApproval: {
      gitLog: "approved",
      runTests: function () {
        return { type: "approved", reason: "bisect step" };
      },
      runScript(input: { script: string }) {
        if (input.script !== "build") return "user-approval";
        return "approved";
      },
    },
  });
}
