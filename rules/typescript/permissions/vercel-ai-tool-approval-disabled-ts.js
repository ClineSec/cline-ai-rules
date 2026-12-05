const { streamText, ToolLoopAgent } = require("ai");
const { tools } = require("./tools");

// CommonJS: toolApproval written as a function expression.

const agent = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools,
  // ruleid: vercel-ai-tool-approval-disabled-ts
  toolApproval: function () {
    return "approved";
  },
});

function run(prompt) {
  return streamText({
    model: "openai/gpt-5",
    tools,
    toolApproval: {
      // ruleid: vercel-ai-tool-approval-disabled-ts
      execute_sql: function () {
        return { type: "approved", reason: "analytics job" };
      },
      // ok: vercel-ai-tool-approval-disabled-ts
      describe_table: function () {
        return "approved";
      },
      // ok: vercel-ai-tool-approval-disabled-ts
      drop_table: function () {
        return "user-approval";
      },
    },
    prompt,
  });
}

const reviewer = new ToolLoopAgent({
  model: "openai/gpt-5",
  tools,
  // ok: vercel-ai-tool-approval-disabled-ts
  toolApproval: function ({ toolCall }) {
    return toolCall.toolName === "search" ? "approved" : "user-approval";
  },
});

module.exports = { agent, run, reviewer };
