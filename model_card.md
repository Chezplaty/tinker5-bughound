# BugHound Mini Model Card (Reflection)

Fill this out after you run BugHound in **both** modes (Heuristic and Gemini).

---

## 1) What is this system?

**Name:** BugHound  
**Purpose:** Analyze a Python snippet, propose a fix, and run reliability checks before suggesting whether the fix should be auto-applied.

**Intended users:** Students learning agentic workflows and AI reliability concepts.

---

## 2) How does it work?

The Bughound agent first plans what it is going to look for which is a fix to the code that is given by the user. It then analyzes the code. The code is scanned for fixed keywords/patterns. The agent then acts on the issues found. When using heuristics, the solutions are hardcoded patterns that edit common problems. When using Gemini, the issues are sent to the LLM and the LLM answers back with its proposed solution. The proposed solution is then tested against a hardcoded scoring formula. Lastly, the agent reflects by taking the score and comparing it against a set threshold to see if the change should be autofixed or not.

---

## 3) Inputs and outputs

**Inputs:**

- What kind of code snippets did you try?

I tried the sample code snippets.

- What was the “shape” of the input (short scripts, functions, try/except blocks, etc.)?

The input were mostly short scripts containing one function that had try/except blocks.

**Outputs:**

- What types of issues were detected?

Issues such as leftover TODO comments, open statements with no close statements, and bare except statements were detected.

- What kinds of fixes were proposed?

Some fixes included getting rid of extra print statements and comments.

- What did the risk report show?

The risk report showed if the autofix should be accepted or not based on the amount of flagged issues present in the proposed code with higher risk meaning a less likely chance the fix should be autofixed.

---

## 4) Reliability and safety rules

List at least **two** reliability rules currently used in `assess_risk`. 

**Rule 1: Generic-only exception check** (flags fixes where every `except` clause is bare `except:` or `except Exception`/`BaseException`)

- What does the rule check? 

It looks at every exception clause in the fixed code and flags it if none of them name a specific exception type.
- Why might that check matter for safety or correctness?

 Generic catches silently swallow real bugs (e.g. `TypeError`, `KeyError`) and hide what actually failed.

- What is a false positive this rule could cause? 

A legitimate top-level `except Exception:` wrapper (e.g. a `main()` that logs and exits) gets penalized even though a catch-all is the right choice there.

- What is a false negative this rule could miss?
 A fix that adds one narrow, wrong exception type (e.g. catches `ValueError` when the code actually raises `KeyError`) passes the check even though the real error is still unhandled.

**Rule 2: Missing return statement check** (flags fixes where `"return"` appears in the original but not in the fixed code)

- What does the rule check? Whether the literal word "return" is present in the original code but absent from the fixed code.
- Why might that check matter for safety or correctness? Dropping a return silently changes a function from value-returning to returning `None`, which can break every caller.
- What is a false positive this rule could cause? Removing a comment or docstring that happened to contain the word "return" (with no actual functional return removed) still trips the check.
- What is a false negative this rule could miss? If the original has multiple return statements and the fix removes only one, the check passes since "return" is still present elsewhere, even though a branch now silently falls through to `None`.

---

## 5) Observed failure modes

Provide at least **two** examples:

1. A time BugHound missed an issue it should have caught  
2. A time BugHound suggested a fix that felt risky, wrong, or unnecessary  

For each, include the snippet (or describe it) and what went wrong.

**1. Missed issue (heuristic mode):** On `flaky_try_except.py`, the file is opened with `f = open(path, "r")` and never wrapped in a `with` statement, so it leaks if `f.read()` raises. Heuristic mode only pattern-matches `print(`/bare `except:`/`TODO`, so it renamed the bare except to `except Exception as e:` and called it fixed without ever noticing the resource leak; Gemini mode caught this same leak and fixed it with a `with` statement.

**2. Risky/unnecessary fix (Gemini mode):** On `print_spam.py`, Gemini flagged "use of print statements for logging/output" as an issue, but its rewritten code left both `print(...)` calls untouched and only added an unused `logger` object — the fix doesn't actually resolve the issue it identified. `assess_risk` still scored this 95/low and marked it safe to auto-apply, since the scorer checks line-count and keyword patterns rather than whether the flagged issue was actually addressed.

---

## 6) Heuristic vs Gemini comparison

Compare behavior across the two modes:

- What did Gemini detect that heuristics did not?

Gemini caught the unclosed-file resource leak in `flaky_try_except.py` (no `with` statement) — a semantic issue heuristics can't see since they only pattern-match `print(`/`except:`/`TODO` keywords.

- What did heuristics catch consistently?

Heuristics reliably caught the three patterns they're built for on every run: print statements, bare `except:`, and TODO comments.

- How did the proposed fixes differ?

Heuristic fixes are fixed regex substitutions applied mechanically (rename `except:`, swap `print(` for `logging.info(`) even when not ideal, while Gemini's fixes were contextual but inconsistent — e.g. it added a `with` statement for the file leak, but on `print_spam.py` it flagged prints as an issue yet left them unchanged in the rewrite.

- Did the risk scorer agree with your intuition?

Mostly yes — it correctly flagged both bare-except rewrites (heuristic and Gemini) as medium/high risk needing review via the generic-catch guardrail. It missed that Gemini's `print_spam.py` "fix" didn't actually change anything relevant, since the scorer checks structural patterns, not whether an issue was truly resolved.

---

## 7) Human-in-the-loop decision

Describe one scenario where BugHound should **refuse** to auto-fix and require human review.

As seen with the `print_spam.py` run, Gemini can flag an issue and produce a "fix" that never actually touches the offending code — that should never be auto-applied since the underlying problem still exists.

- What trigger would you add?

For each issue, check whether the pattern that triggered it (e.g. `print(` for a print-statement issue, `except:` for a bare-except issue) is still present unchanged in `fixed_code`; if a medium/high-severity issue's triggering pattern is untouched, force `should_autofix = False`.

- Where would you implement it (risk_assessor vs agent workflow vs UI)?

In `risk_assessor.assess_risk`, alongside the existing structural checks, so fix-verification logic stays centralized in the guardrail layer rather than scattered across the agent or UI.

- What message should the tool show the user?

"BugHound flagged an issue but couldn't confirm the rewritten code actually fixes it — please review manually before applying."

---

## 8) Improvement idea

Propose one improvement that would make BugHound more reliable *without* making it dramatically more complex.

Examples:

- A better output format and parsing strategy
- A new guardrail rule + test
- A more careful “minimal diff” policy
- Better detection of changes that alter behavior

Write your idea clearly and briefly.

Better detection of changes that alter behavior would make BugHound more reliable. This can maybe be done by having the LLM set up a testcase for the original code that passes it and then running it on the new proposed code, making sure that both passes. The user would need to clarify that original intent of the code should not be changed since there are times when users want the code to have a different functionality.
