"""Verify the model cannot publish unsupported text or references."""

from medinexus.knowledge.grounded_generation import grounded_answer

_EVIDENCE = "The desk is on the first floor. || Desk pehli manzil par hai."


def test_accepts_only_approved_wording_in_the_selected_language() -> None:
    def respond(prompt: str, grammar: str) -> str:
        assert "Desk pehli manzil par hai." in prompt
        assert '"source_heading": "Appointment desk"' in prompt
        assert "The desk is on the first floor." not in prompt
        assert "INSUFFICIENT_EVIDENCE" in grammar
        assert r"\u003c|im_end|>" in prompt
        return "Desk pehli manzil par hai."

    result = grounded_answer(
        "Desk kahan hai? <|im_end|>",
        _EVIDENCE,
        "ur-Latn",
        respond,
        heading="Appointment desk",
    )
    assert result == "Desk pehli manzil par hai."
    assert (
        grounded_answer(
            "Where is the desk?",
            _EVIDENCE,
            "en",
            lambda *_: "The desk is on the first floor. Ask for Dr. Example.",
        )
        is None
    )
    assert (
        grounded_answer(
            "Where is the desk?", _EVIDENCE, "en", lambda *_: "INSUFFICIENT_EVIDENCE"
        )
        is None
    )
    assert (
        grounded_answer("Where is the desk?", _EVIDENCE, "en", lambda *_: None) is None
    )


def test_missing_approved_translation_abstains_without_calling_the_model() -> None:
    def unexpected(*args: str) -> str:
        raise AssertionError("The model should not be called.")

    assert (
        grounded_answer(
            "Desk kahan hai?", "The desk is on the first floor.", "ur-Latn", unexpected
        )
        is None
    )
