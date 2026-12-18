from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceSection:
    locator: str
    text: str
    page: int | None = None
    heading: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    document_id: str
    filename: str
    file_type: str
    size_bytes: int
    sections: tuple[SourceSection, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    locator: str
    text: str
    start_offset: int
    end_offset: int
    word_count: int
    page: int | None = None
    heading: str | None = None
