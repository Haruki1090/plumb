---
name: no-comments
description: "Audit and remove avoidable code comments when explicitly invoked with no-comments, comment wo seiri shite, fuyona comment wo keshite, or comment ni tayoranaide."
disable-model-invocation: true
---

# Remove avoidable comments

Use the files named by the user. Otherwise inspect comments added or changed in the current diff. Do not turn an unscoped invocation into a repository-wide rewrite.

Classify each scoped comment:

- **restatement**: repeats syntax, a type, or a nearby name;
- **own-code explanation**: explains control flow or data shape that can be made clear in code;
- **workaround or suppression**: hides a defect, lint escape, or unsupported path;
- **external constraint**: records a platform quirk, protocol rule, compatibility fact, or other behavior outside the repository's control;
- **required contract text**: license, generated marker, public API documentation, or tool directive.

Delete restatements. For confusing own code, use `playbooks/refactoring.md` to make the smallest behavior-preserving reshape, then remove the obsolete comment. For workarounds and suppressions, trace the root cause; fix it only inside the authorized scope, otherwise report it. Keep external constraints and required contract text when their source and affected code are specific.

Do not delete comments blindly, change public behavior to reduce a comment count, or remove a suppression without running the check it controls. Run targeted tests, type checks, or lints for every code change.

Return counts for removed and retained comments, retained locations with reasons, root-cause fixes, exact validation commands, and open constraints that need broader work.
