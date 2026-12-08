---
name: explain-me
description: Build an interactive HTML explainer document for a concept, with prose, colorful charts and interactive figures. Use when the user asks to explain, visualize or teach a concept.
disable-model-invocation: true
---

# Interactive explainer

The `explain-me` agent writes the HTML file; you only brief it and relay. Keeping the HTML
out of this session is the point.

Concept requested: `$ARGUMENTS`

## 1. Dispatch the agent

Launch the `explain-me` agent (Agent tool, `subagent_type: "explain-me"`) with a brief
containing:

- the concept, in the user's own words, and the language they wrote in;
- the audience and the purpose, if the session makes them clear (onboarding a teammate,
  a client-facing walkthrough, convincing oneself of a formula…);
- the repo files and symbols the explanation must draw on, as paths and names: the agent
  reads them itself;
- every fact established in this session that the agent cannot find in files: numbers
  measured, decisions taken, a bug just diagnosed, the question that triggered the request.
  Short and factual.

Then wait. The agent reads, writes, opens and verifies the file on its own.

## 2. Relay

Give the user the file path, the section titles and the figure list as returned by the agent.
If the user then asks for a change or an addition, send it to the same agent (SendMessage
with its name, so it keeps the brief and the file in context) rather than editing the HTML
here.
