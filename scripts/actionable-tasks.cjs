"use strict";

const marker = /\b(?:TODO|FIXME|(?:todo|fixme)(?=[:(]))\b/;
// Limit each task to its own text, even when a block contains several.
const tasks = new RegExp(`${marker.source}.*?(?=${marker.source}|$)`, "gm");

module.exports = {
  meta: {
    type: "suggestion",
    schema: [],
    messages: {
      missing: 'Give this task an issue (#123), owner (@name) or removal condition ("remove when …").',
    },
  },
  create(context) {
    const source = context.sourceCode;
    return {
      Program() {
        for (const comment of source.getAllComments()) {
          for (const match of comment.value.matchAll(tasks)) {
            if (/#\d+\b|^(?:TODO|FIXME)[: (]*@[a-z0-9][\w-]*\b|\bremove when\s+\w/i.test(match[0])) {
              continue;
            }
            const start = comment.range[0] + 2 + match.index;
            context.report({
              loc: {
                start: source.getLocFromIndex(start),
                end: source.getLocFromIndex(start + match[0].length),
              },
              messageId: "missing",
            });
          }
        }
      },
    };
  },
};
