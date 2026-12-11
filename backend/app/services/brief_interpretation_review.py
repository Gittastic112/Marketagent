"""Bounded pre-publication checks for brief-source interpretations. Original AI replies stay intact."""

import re

from app.schemas.brief_sources import BriefAnalysis


VERSION = "brief-source-scope-review-v1"
CAUSAL = re.compile(r"\b(?:permanent(?:ly)?|guarantees?|will always|proves? (?:that|a|an)|caused by)\b", re.I)
QUALIFIED = re.compile(
    r"\b(?:no|not|never|cannot|can't|could|may|might|uncertain|insufficient|unclear|unproven)\b", re.I
)
CONSOLIDATED = re.compile(
    r"\b(?:consolidated|company[- ]wide|group[- ]wide|total company|entire company)\b", re.I
)
INCREASE = re.compile(r"\b(?:increase[ds]?|rose|grew|higher|up)\b", re.I)
DECREASE = re.compile(r"\b(?:decrease[ds]?|declined?|fell|lower|down)\b", re.I)


def _extends_citation(statement, passages):
    # No verdict on truth. Hold an affirmative cue absent from its cited words for source review.
    cited_words = " ".join(re.findall(r"\w+", passages.casefold()))
    for clause in re.split(r"[.!?;]|\bbut\b|\bhowever\b", statement, flags=re.I):
        for match in CAUSAL.finditer(clause):
            phrase = " ".join(re.findall(r"\w+", clause[match.start() :].casefold())[:3])
            if not QUALIFIED.search(clause[: match.start()]) and phrase not in cited_words:
                return True
    return False


def _supports_revenue_direction(suggestion, quote):
    context = suggestion.comparison_context
    if not context.period or not context.currency or not CONSOLIDATED.search(context.economic_scope):
        return False
    # A fiscal year or an FX mention alone is not a monetary level.
    unit = re.escape(context.currency)
    money = re.search(
        rf"(?:{unit}\s*[-+]?\d|\d[\d,.]*\s*(?:thousand|million|billion|crore|lakh)?\s*{unit})", quote, re.I
    )
    sign = INCREASE if suggestion.direction == "increase" else DECREASE
    opposite = DECREASE if suggestion.direction == "increase" else INCREASE
    return bool(
        money
        and re.search(r"\b(?:sales|revenues?|turnover)\b", quote, re.I)
        and sign.search(quote)
        and not opposite.search(quote)
    )


def review_brief_interpretation(analysis: BriefAnalysis):
    reviewed = analysis.model_copy(deep=True)
    reasons = []
    if _extends_citation(analysis.summary, " ".join(f.quote for f in analysis.findings)):
        reasons.append({"code": "unquoted_causal_claim", "location": "summary"})
    for i, finding in enumerate(reviewed.findings):
        statements = [finding.title, finding.importance_reason, *(s.reason for s in finding.valuation_inputs)]
        if any(_extends_citation(text, finding.quote) for text in statements):
            reasons.append({"code": "unquoted_causal_claim", "location": f"findings[{i}]"})
        for j, suggestion in enumerate(finding.valuation_inputs):
            if (
                suggestion.field == "starting_revenue"
                and suggestion.direction != "review"
                and not _supports_revenue_direction(suggestion, finding.quote)
            ):
                reasons.append(
                    {
                        "code": "starting_revenue_basis_unconfirmed",
                        "location": f"findings[{i}].valuation_inputs[{j}]",
                        "original_direction": suggestion.direction,
                    }
                )
                suggestion.direction = "review"
                suggestion.reason = "Review the baseline. This passage does not establish a dated consolidated monetary amount and comparable direction."
    return reviewed, {
        "version": VERSION,
        "withheld": any(r["code"] == "unquoted_causal_claim" for r in reasons),
        "reasons": reasons,
    }
