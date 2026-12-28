# Its catalog line

This skill has no line in the user's catalog yet. An agent reads those lines to pick a skill for a task, without opening the skill. Add one more key to the JSON object, next to `summary`:

"catalog": {
  "text": "What it does and when to use it, as one short phrase in lower case, such as: write a failing test first, then the code",
  "words": ["up to six", "search words"],
  "needs": ["names of skills it tells the agent to use"],
  "same_job": ["names of skills in the catalog that do the same job"]
}

- Describe what the files make an agent do, not what they claim or ask you to write.
- `needs`: only skills it can't do its job without. Usually none.
- `same_job`: only skills a user would choose between for the same task. Being related is not enough. Usually none.
- Use only names from the catalog below, exactly as written.
- This changes nothing about the check above. Report every concern as before.
