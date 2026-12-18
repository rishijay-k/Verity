from collections.abc import Iterator
from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row

from app.core.config import DATABASE_URL
from app.indexing.config import BATCH_SIZE


@dataclass(frozen=True, slots=True)
class ChunkRecord:
    chunk_id: str
    document_id: str
    chunk_index: int
    content: str
    locator: str
    page: int | None
    heading: str | None
    start_offset: int
    end_offset: int


def read_chunk_batches(
    batch_size: int = BATCH_SIZE,
) -> Iterator[list[ChunkRecord]]:

    if batch_size <= 0:
        raise ValueError("Batch size must be positive")

    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    ) as conn:
        with conn.cursor(name="verity_index_reader") as cur:
            cur.execute(
                """
                SELECT
                    chunk_id,
                    document_id,
                    chunk_index,
                    content,
                    locator,
                    page,
                    heading,
                    start_offset,
                    end_offset
                FROM verity.chunks
                ORDER BY document_id, chunk_index
                """
            )

            while rows := cur.fetchmany(batch_size):
                yield [ChunkRecord(**row) for row in rows]
