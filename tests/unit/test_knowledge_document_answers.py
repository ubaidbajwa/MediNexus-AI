"""Exercise conservative evidence selection on synthetic passages."""

from medinexus.knowledge.document_answers import build_chunks, retrieve_passage


def test_retrieval_abstains_on_ambiguous_or_partially_matching_evidence() -> None:
    chunks = build_chunks(
        (
            ("Help desk location: Beside the main entrance.", 1),
            ("Help desk hours: 08:00-16:00", 2),
            ("Parking entrance: Use the south gate.", 3),
        )
    )
    assert retrieve_passage("Where is the help desk?", chunks) is None
    assert retrieve_passage("Where is the staff parking entrance?", chunks) is None
    match = retrieve_passage("Where is the parking entrance?", chunks)
    assert match is not None
    assert (match.text, match.page) == ("Use the south gate.", 3)


def test_concept_embeddings_match_paraphrases_without_dropping_qualifiers() -> None:
    chunks = build_chunks(
        (
            ("Appointment desk: On the first floor.", 2),
            ("Visitor badges: Collect them from security.", 3),
        )
    )
    booking = retrieve_passage("Where can I find the booking counter?", chunks)
    assert booking is not None
    assert (booking.heading, booking.page) == ("Appointment desk", 2)
    passes = retrieve_passage("Where can I get guest passes?", chunks)
    assert passes is not None
    assert passes.heading == "Visitor badges"
    assert retrieve_passage("Where is the ICU booking counter?", chunks) is None


def test_equal_semantic_matches_abstain() -> None:
    chunks = build_chunks(
        (
            ("Appointment desk: On the first floor.", 1),
            ("Booking counter: Beside the lobby.", 2),
        )
    )
    assert retrieve_passage("Where is the booking desk?", chunks) is None
    exact = retrieve_passage("Where is the appointment desk?", chunks)
    assert exact is not None
    assert exact.page == 1


def test_dense_ranking_checks_score_margin_and_required_qualifiers() -> None:
    chunks = build_chunks(
        (
            ("Appointment desk: First floor.", 1),
            ("Help desk: Main entrance.", 2),
        )
    )
    question = "Where is the reservation counter?"
    selected = retrieve_passage(question, chunks, scorer=lambda *_: (0.90, 0.81))
    assert selected is not None and selected.page == 1
    assert retrieve_passage(question, chunks, scorer=lambda *_: (0.89, 0.885)) is None
    assert retrieve_passage(question, chunks, scorer=lambda *_: (0.79, 0.77)) is None
    assert (
        retrieve_passage(question, chunks, scorer=lambda *_: (float("nan"), 0.9))
        is None
    )
    assert (
        retrieve_passage(f"ICU {question}", chunks, scorer=lambda *_: (0.99, 0.8))
        is None
    )
    assert (
        retrieve_passage(
            "Where is the parking entrance?", chunks, scorer=lambda *_: (0.91, 0.99)
        )
        is None
    )


def test_roman_urdu_continuation_must_be_adjacent_and_on_the_same_page() -> None:
    chunks = build_chunks(
        (
            ("Help desk: Next to the main door.", 1),
            ("Roman Urdu: Main darwaze ke paas.", 1),
            ("Appointment desk: First floor.", 1),
            ("Roman Urdu: Pehli manzil.", 2),
            ("Parking gate: South gate.", 2),
            ("Unlabeled content", 2),
            ("Roman Urdu: Janubi darwaza.", 2),
        )
    )
    assert [chunk.text for chunk in chunks] == [
        "Next to the main door. || Main darwaze ke paas.",
        "First floor.",
        "South gate.",
    ]


def test_dense_ranking_uses_approved_language_and_keeps_the_confidence_margin() -> None:
    chunks = build_chunks(
        (
            ("Appointment desk: First floor.", 1),
            ("Help desk location: Across the lobby.", 2),
            ("Roman Urdu: Lobby ke samne.", 2),
        )
    )

    def score(question: str, passages: tuple[str, ...]) -> tuple[float, ...]:
        assert question == "Help desk kahan hai?"
        assert passages[0] == "Appointment desk: First floor."
        if passages[1] == "Help desk location: Lobby ke samne.":
            return (0.825, 0.89)
        assert passages[1] == "Help desk location: Across the lobby."
        return (0.825, 0.833)

    question = "Help desk kahan hai?"
    assert retrieve_passage(question, chunks, scorer=score) is None
    selected = retrieve_passage(question, chunks, scorer=score, language="ur-Latn")
    assert selected == chunks[1]
    assert (
        retrieve_passage(
            question,
            chunks,
            scorer=lambda _, passages: (
                (0.85, 0.89) if "Across the lobby" in passages[1] else (0.85, 0.79)
            ),
            language="ur-Latn",
        )
        == chunks[1]
    )
    assert (
        retrieve_passage(
            question, chunks, scorer=lambda *_: (0.88, 0.885), language="ur-Latn"
        )
        is None
    )
