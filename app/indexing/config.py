from app.core.config import ROOT

DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"

DENSE_DIMENSIONS = 384

COLLECTION = "verity_chunks_v1"

DENSE_VECTOR = "dense"
SPARSE_VECTOR = "bm25"

BATCH_SIZE = 32

MODEL_CACHE = ROOT / "data" / "models"
