"use strict";

const { RuleTester } = require("eslint");
const rule = require("./actionable-tasks.cjs");

new RuleTester().run("actionable-tasks", rule, {
  valid: [
    'const text = "TODO later";',
    "// TODO: clean up in #123",
    "/* FIXME(@dev-team): retry */",
    "// todo: remove when the old endpoint closes",
    "// TODOS are tracked elsewhere",
    "// Renders the todo list",
    "// Add a todo to the store",
    "// TODO: return the todo list in #123",
  ],
  invalid: [
    {
      code: "// fixme(): later",
      errors: [{ messageId: "missing" }],
    },
    {
      code: "/* TODO #123\n * FIXME later */",
      errors: [{ messageId: "missing", line: 2, column: 4 }],
    },
    {
      code: "// TODO later FIXME #4",
      errors: [{ messageId: "missing", line: 1, column: 4 }],
    },
    {
      code: "// todo: remove when\n// FIXME: email me@example.com",
      errors: [{ messageId: "missing" }, { messageId: "missing" }],
    },
  ],
});
