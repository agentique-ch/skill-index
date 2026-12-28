# 10. Adding a repo means you trust its author

Accepted, 2026-12-28.

**Decision:** there is no list of trusted authors. `add` downloads the repo you name without a question.

**Why:** naming a repo is already the decision, so the question asked the same thing twice. Adding runs nothing and turns nothing on. Each skill is still checked before you turn it on, and a concern still needs your approval.

**Cost:** an agent can add any repo you ask it to, and nothing warns about a name that only looks like a known author.
