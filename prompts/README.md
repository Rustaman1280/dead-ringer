# Prompts

Prompts used by the backend agents (the public web app and `ringer resurrect`).

- `archaeologist.md`: legacy code to spec
- `exorcist.md`: spec to Python 3 port
- `exorcist-repair.md`: repair a port from a Witness counterexample

The Kiro Crew workers use the same prompts: their instructions in `.kiro/agents/prompts/` tell
them to run `ringer prompt <role>`, which prints exactly what the backend would send to the
model. (Kiro Crew requires an agent's prompt file to live inside the agent directory.)
