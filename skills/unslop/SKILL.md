---
name: unslop
description: "Rewrite text to remove formulaic AI prose when explicitly invoked with unslop, AI kusasa wo keshite, shizen ni kaite, or motto ningen rashiku."
disable-model-invocation: true
---

# Rewrite without AI mannerisms

Rewrite the supplied text without changing its facts, commitments, technical meaning, citations, or intended audience.

- Lead with the concrete result or claim. Delete previews, praise, filler, generic conclusions, and chatbot closers.
- Use plain verbs and active voice. Name the actor when it matters.
- Keep one stable name for each thing and one main claim per sentence.
- Replace vague authority with a named source or remove the attribution.
- Remove hype, decorative metaphors, forced contrasts, forced groups of three, and claims about how something feels when a mechanism or number is available.
- Use sentence-case headings. Avoid decorative emoji, excessive bold labels, and dashes used as sentence connectors.
- Keep necessary uncertainty. Do not strengthen a hedge, result, or recommendation merely to sound decisive.

Do not rewrite code, commands, identifiers, literal strings, quoted source text, or legal wording unless the user explicitly included them in scope. When ambiguity would change meaning, preserve the original and flag the phrase instead of guessing.

Return only the rewritten text unless the user asked for an edit rationale or before-and-after comparison.
