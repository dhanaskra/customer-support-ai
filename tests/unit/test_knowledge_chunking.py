
import pytest

from app.modules.knowledge.chunking import (
    ChunkingConfig,
    apply_token_overlap,
    build_semantic_groups,
    chunk_markdown,
    cosine_similarity,
    parse_markdown_sections,
)


def fake_embedding_function(texts: list[str]) -> list[list[float]]:
    """Return deterministic embeddings for testing."""

    embeddings = []

    for text in texts:
        lowered = text.lower()

        if "shipping" in lowered or "delivery" in lowered:
            embeddings.append([1.0, 0.0, 0.0])
        elif "refund" in lowered or "payment" in lowered:
            embeddings.append([0.0, 1.0, 0.0])
        else:
            embeddings.append([0.0, 0.0, 1.0])

    return embeddings


def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)


def test_parse_markdown_sections():
    content = """
# Shipping

Customers can track shipping.

## Delivery Delays

Delivery may be delayed.

# Refunds

Refunds follow our policy.
"""

    sections = parse_markdown_sections(content)

    assert len(sections) == 3
    assert sections[0][0] == "Shipping"
    assert sections[1][0] == "Delivery Delays"
    assert sections[2][0] == "Refunds"


def test_build_semantic_groups():
    blocks = [
        "Shipping tracking information",
        "Delivery status information",
        "Refund eligibility information",
    ]

    embeddings = [
        [1.0, 0.0],
        [0.99, 0.01],
        [0.0, 1.0],
    ]

    config = ChunkingConfig(
        min_tokens=1,
        target_tokens=300,
        max_tokens=500,
        similarity_threshold=0.75,
    )

    groups = build_semantic_groups(blocks, embeddings, config)

    assert len(groups) == 2
    assert len(groups[0]) == 2
    assert len(groups[1]) == 1


def test_chunk_markdown():
    content = """
# Shipping

Customers can track shipping information.

Delivery status helps customers understand their order.

# Refunds

Refund eligibility depends on the refund policy.
"""

    config = ChunkingConfig(
        min_tokens=1,
        target_tokens=300,
        max_tokens=500,
        similarity_threshold=0.75,
    )

    chunks = chunk_markdown(
        content=content,
        embed_texts=fake_embedding_function,
        config=config,
    )

    assert len(chunks) == 2
    assert chunks[0].section_title == "Shipping"
    assert chunks[1].section_title == "Refunds"
    assert chunks[0].token_count > 0
    assert chunks[1].token_count > 0


def test_apply_token_overlap():
    import tiktoken

    chunks = [
        "Customers can track their shipping orders.",
        "Delivery delays may happen because of weather.",
    ]

    result = apply_token_overlap(chunks, overlap_tokens=3)

    encoding = tiktoken.get_encoding("cl100k_base")
    previous_tokens = encoding.encode(chunks[0])
    expected_overlap = encoding.decode(previous_tokens[-3:])

    assert result[0] == chunks[0]
    assert result[1].startswith(expected_overlap + "\n\n")
    assert chunks[1] in result[1]


def test_apply_token_overlap_zero():
    chunks = ["First chunk", "Second chunk"]

    result = apply_token_overlap(chunks, overlap_tokens=0)

    assert result == chunks


def test_apply_token_overlap_single_chunk():
    chunks = ["Only one chunk"]

    result = apply_token_overlap(chunks, overlap_tokens=30)

    assert result == chunks
