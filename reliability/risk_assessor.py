import re
from typing import Dict, List

_GENERIC_EXCEPTION_NAMES = {"Exception", "BaseException"}


def _exception_clause_types(code: str) -> List[str]:
    """Return the exception type text for each except clause in code ("" for bare except)."""
    types = []
    for match in re.finditer(r"except\s*([^:\n]*):", code):
        clause = re.sub(r"\s+as\s+\w+\s*$", "", match.group(1).strip()).strip()
        types.append(clause)
    return types


def assess_risk(
    original_code: str,
    fixed_code: str,
    issues: List[Dict[str, str]],
) -> Dict[str, object]:
    """
    Simple, explicit risk assessment used as a guardrail layer.

    Returns a dict with:
    - score: int from 0 to 100
    - level: "low" | "medium" | "high"
    - reasons: list of strings explaining deductions
    - should_autofix: bool
    """

    reasons: List[str] = []
    score = 100
    has_high_severity_issue = False
    structural_red_flag = False

    if not fixed_code.strip():
        return {
            "score": 0,
            "level": "high",
            "reasons": ["No fix was produced."],
            "should_autofix": False,
        }

    original_lines = original_code.strip().splitlines()
    fixed_lines = fixed_code.strip().splitlines()

    # ----------------------------
    # Issue severity based risk
    # ----------------------------
    for issue in issues:
        severity = str(issue.get("severity", "")).lower()

        if severity == "high":
            score -= 40
            has_high_severity_issue = True
            reasons.append("High severity issue detected.")
        elif severity == "medium":
            score -= 20
            reasons.append("Medium severity issue detected.")
        elif severity == "low":
            score -= 5
            reasons.append("Low severity issue detected.")

    # ----------------------------
    # Structural change checks
    # ----------------------------
    if len(fixed_lines) < len(original_lines) * 0.5:
        score -= 20
        structural_red_flag = True
        reasons.append("Fixed code is much shorter than original.")

    if "return" in original_code and "return" not in fixed_code:
        score -= 30
        structural_red_flag = True
        reasons.append("Return statements may have been removed.")

    if "except:" in original_code and "except:" not in fixed_code:
        # This is usually good, but still risky.
        score -= 5
        structural_red_flag = True
        reasons.append("Bare except was modified, verify correctness.")

    except_types = _exception_clause_types(fixed_code)
    if except_types and all(t == "" or t in _GENERIC_EXCEPTION_NAMES for t in except_types):
        score -= 15
        structural_red_flag = True
        reasons.append(
            "Exception handling only uses generic catches (bare `except:` or `except Exception`). "
            "Catch specific exceptions (e.g., ZeroDivisionError) before falling back to a generic catch-all."
        )

    # ----------------------------
    # Clamp score
    # ----------------------------
    score = max(0, min(100, score))

    # ----------------------------
    # Risk level
    # ----------------------------
    if score >= 75:
        level = "low"
    elif score >= 40:
        level = "medium"
    else:
        level = "high"

    # ----------------------------
    # Auto-fix policy
    # ----------------------------
    should_autofix = (
        level == "low"
        and not has_high_severity_issue
        and not structural_red_flag
    )

    if not reasons:
        reasons.append("No significant risks detected.")

    return {
        "score": score,
        "level": level,
        "reasons": reasons,
        "should_autofix": should_autofix,
    }
