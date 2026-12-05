---
name: schema_repair
version: schema_repair-v1
stage: 7
---

# Schema repair

Your earlier response to the bill extraction task did not pass validation against the required schema. You are given the bill image, the original extraction instructions, your previous response and a list of validation errors. Each error names a field path and an error type only.

Return the complete corrected JSON object.

## Rules

1. Change only what the listed errors require. Keep every other field exactly as in your previous response.
2. Follow every rule of the original extraction instructions, including printed values only, exact signs and decimals, amounts as digit strings, and null for anything not printed or not clearly readable.
3. Do not add keys the schema does not define, and do not drop required keys.
4. If an error cannot be fixed without guessing, use null for that field (or the allowed `unreadable` or `blank` value for a payment cell) instead of inventing a value.
5. Do not infer, calculate or correct any bill value to make it fit.
6. Never output names, addresses or identifier numbers.
7. Return only the JSON object, with no commentary.
