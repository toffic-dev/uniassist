"""Split extracted blocks into overlapping passages of roughly `size` words."""
from dataclasses import dataclass


@dataclass
class Chunk:
    section: str | None
    content: str

    @property
    def words(self) -> int:
        return len(self.content.split())


def chunk_blocks(blocks: list[tuple[str | None, str]], size: int = 400, overlap: int = 60,
                 min_words: int = 25) -> list[Chunk]:
    """A new passage starts at a new section heading (once the current one has `min_words`), or when the
    current one reaches `size` words; then the last `overlap` words are carried into the next passage."""
    overlap = min(overlap, size // 2)
    chunks: list[Chunk] = []
    buf: list[str] = []
    fresh = 0  # words in buf that are not just carried-over overlap
    section: str | None = None

    for heading, text in blocks:
        if heading != section and fresh >= min_words:
            chunks.append(Chunk(section, " ".join(buf)))
            buf, fresh = [], 0
        if fresh == 0:
            section = heading
        for w in text.split():
            buf.append(w)
            fresh += 1
            if len(buf) >= size:
                chunks.append(Chunk(section, " ".join(buf)))
                buf, fresh = buf[len(buf) - overlap:] if overlap else [], 0
    if fresh:
        if fresh < min_words and chunks:
            chunks[-1].content += " " + " ".join(buf[len(buf) - fresh:])
        else:
            chunks.append(Chunk(section, " ".join(buf)))

    seen, unique = set(), []
    for c in chunks:
        if c.words >= 5 and c.content not in seen:
            seen.add(c.content)
            unique.append(c)
    return unique
