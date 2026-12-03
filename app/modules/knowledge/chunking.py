
import re
from collections.abc import Callable
from dataclasses import dataclass

import tiktoken

EmbeddingFunction = Callable[[list[str]], list[list[float]]]


@dataclass(frozen=True)
class ChunkingConfig:
    """Configuration for semantic document chunking."""

    min_tokens: int = 100
    target_tokens: int = 300
    max_tokens: int = 500
    similarity_threshold: float = 0.75
    overlap_tokens: int = 30


@dataclass
class SemanticChunk:
    """A semantically grouped document chunk."""

    section_title: str
    content: str
    chunk_index: int
    token_count: int


def count_tokens(text: str) -> int:
    """Count tokens using the embedding model's tokenizer."""

    encoding = tiktoken.get_encoding("cl100k_base")
    return len(encoding.encode(text))


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:
    """Calculate cosine similarity between two embedding vectors."""

    if len(vector_a) != len(vector_b):
        raise ValueError("Embedding dimensions must match")

    dot_product = sum(a * b for a, b in zip(vector_a, vector_b, strict=True))

    magnitude_a = sum(a * a for a in vector_a) ** 0.5
    magnitude_b = sum(b * b for b in vector_b) ** 0.5

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)


def parse_markdown_sections(content: str) -> list[tuple[str, list[str]]]:
    """
    Parse Markdown content into sections using headings.

    Paragraphs and lists under the same heading are kept together
    as individual text units.
    """

    sections: list[tuple[str, list[str]]] = []

    current_title = "General"
    current_blocks: list[str] = []
    current_block: list[str] = []

    def save_block() -> None:
        if current_block:
            current_blocks.append("\n".join(current_block).strip())
            current_block.clear()

    def save_section() -> None:
        save_block()

        if current_blocks:
            sections.append((current_title, current_blocks.copy()))
            current_blocks.clear()

    for line in content.splitlines():
        heading_match = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)

        if heading_match:
            save_section()
            current_title = heading_match.group(2).strip()
            continue

        if not line.strip():
            save_block()
            continue

        current_block.append(line)

    save_section()

    return sections


def split_oversized_text(
    text: str,
    max_tokens: int,
) -> list[str]:
    """Split oversized text into smaller sentence-based units."""

    if count_tokens(text) <= max_tokens:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text.strip())

    parts: list[str] = []
    current_part: list[str] = []

    for sentence in sentences:
        candidate = " ".join(current_part + [sentence])

        if current_part and count_tokens(candidate) > max_tokens:
            parts.append(" ".join(current_part))
            current_part = [sentence]
        else:
            current_part.append(sentence)

    if current_part:
        parts.append(" ".join(current_part))

    return parts


def build_semantic_groups(
    blocks: list[str],
    embeddings: list[list[float]],
    config: ChunkingConfig,
) -> list[list[str]]:
    """Group consecutive blocks using embedding similarity."""

    if len(blocks) != len(embeddings):
        raise ValueError("Each text block must have one embedding")

    groups: list[list[str]] = []
    current_group: list[str] = []

    for index, block in enumerate(blocks):
        if not current_group:
            current_group.append(block)
            continue

        current_text = "\n\n".join(current_group)
        current_tokens = count_tokens(current_text)
        candidate_tokens = count_tokens(current_text + "\n\n" + block)

        similarity = cosine_similarity(
            embeddings[index - 1],
            embeddings[index],
        )

        should_split = (
            similarity < config.similarity_threshold
            or candidate_tokens > config.target_tokens
        )

        if should_split and current_tokens >= config.min_tokens:
            groups.append(current_group)
            current_group = [block]
        else:
            current_group.append(block)

    if current_group:
        groups.append(current_group)

    return groups


def apply_size_limits(
    groups: list[list[str]],
    config: ChunkingConfig,
) -> list[str]:
    """Enforce maximum chunk size and merge very small chunks."""

    chunks: list[str] = []

    for group in groups:
        text = "\n\n".join(group)

        if count_tokens(text) <= config.max_tokens:
            chunks.append(text)
            continue

        parts = split_oversized_text(text, config.max_tokens)
        chunks.extend(parts)

    merged_chunks: list[str] = []

    for chunk in chunks:
        if not merged_chunks:
            merged_chunks.append(chunk)
            continue

        previous = merged_chunks[-1]
        combined = previous + "\n\n" + chunk

        if (
            count_tokens(chunk) < config.min_tokens
            and count_tokens(combined) <= config.max_tokens
        ):
            merged_chunks[-1] = combined
        else:
            merged_chunks.append(chunk)

    return merged_chunks

def apply_token_overlap(
    chunks: list[str],
    overlap_tokens: int,
) -> list[str]:
    """Add trailing tokens from the previous chunk to the next chunk."""

    if overlap_tokens <= 0 or len(chunks) <= 1:
        return chunks

    encoding = tiktoken.get_encoding("cl100k_base")
    overlapped_chunks = [chunks[0]]

    for index in range(1, len(chunks)):
        previous_tokens = encoding.encode(chunks[index - 1])
        current_chunk = chunks[index]

        overlap = previous_tokens[-overlap_tokens:]
        overlap_text = encoding.decode(overlap)

        overlapped_chunks.append(
            overlap_text + "\n\n" + current_chunk
        )

    return overlapped_chunks


def chunk_markdown(
    content: str,
    embed_texts: EmbeddingFunction,
    config: ChunkingConfig | None = None,
) -> list[SemanticChunk]:
    """
    Convert Markdown content into semantic chunks.

    The embedding function is injected so the chunking module
    remains independent of any particular embedding provider.
    """

    config = config or ChunkingConfig()

    if not (
        0 < config.min_tokens <= config.target_tokens <= config.max_tokens
    ):
        raise ValueError("Invalid chunk size configuration")

    if not 0 <= config.similarity_threshold <= 1:
        raise ValueError("Similarity threshold must be between 0 and 1")

    sections = parse_markdown_sections(content)

    result: list[SemanticChunk] = []
    chunk_index = 0

    for section_title, original_blocks in sections:
        blocks: list[str] = []

        for block in original_blocks:
            blocks.extend(
                split_oversized_text(block, config.max_tokens)
            )

        if not blocks:
            continue

        embeddings = embed_texts(blocks)

        if len(embeddings) != len(blocks):
            raise ValueError(
                "Embedding provider returned an incorrect number of vectors"
            )

        semantic_groups = build_semantic_groups(
            blocks,
            embeddings,
            config,
        )

        final_chunks = apply_size_limits(
            semantic_groups,
            config,
        )

        final_chunks = apply_token_overlap(
    final_chunks,
    config.overlap_tokens,
)

        for chunk_content in final_chunks:
            result.append(
                SemanticChunk(
                    section_title=section_title,
                    content=chunk_content,
                    chunk_index=chunk_index,
                    token_count=count_tokens(chunk_content),
                )
            )

            chunk_index += 1

    return result
