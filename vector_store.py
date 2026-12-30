"""Embedded persistent Qdrant vector store; no server, Docker or WSL required."""
from __future__ import annotations
import hashlib, re, uuid
from typing import Any
from qdrant_client import QdrantClient, models
from config import QDRANT_DIR, COLLECTION_NAME, EMBEDDING_DIM, QDRANT_HNSW_M, QDRANT_EF_SEARCH, QDRANT_EF_CONSTRUCT, CHUNK_SIZE, CHUNK_OVERLAP, TOP_K
from embeddings import encode_documents, encode_query
_client = None

def get_client():
    global _client
    if _client is None:
        _client = QdrantClient(path=str(QDRANT_DIR))
    return _client

def ensure_collection():
    client = get_client()
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(size=EMBEDDING_DIM, distance=models.Distance.COSINE),
            hnsw_config=models.HnswConfigDiff(m=QDRANT_HNSW_M, ef_construct=QDRANT_EF_CONSTRUCT))
    else:
        info = client.get_collection(COLLECTION_NAME)
        vectors = info.config.params.vectors
        if isinstance(vectors, dict):
            vectors = next(iter(vectors.values()))
        size = getattr(vectors, "size", None)
        distance = getattr(vectors, "distance", None)
        if size != EMBEDDING_DIM or distance != models.Distance.COSINE:
            raise RuntimeError(
                f"Existing Qdrant collection '{COLLECTION_NAME}' is incompatible "
                f"(size={size}, distance={distance}); preserve the old data and migrate "
                f"to a new collection instead of silently mixing embeddings.")
        hnsw = getattr(info.config, "hnsw_config", None)
        existing_m = getattr(hnsw, "m", None)
        if existing_m not in (None, QDRANT_HNSW_M):
            raise RuntimeError(
                f"Existing collection HNSW M={existing_m}, expected {QDRANT_HNSW_M}; "
                "create a separately named collection and migrate explicitly.")

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = re.sub(r"\s+", " ", str(text)).strip()
    if not text: return []
    if chunk_size <= overlap: raise ValueError("CHUNK_SIZE must exceed CHUNK_OVERLAP")
    result=[]; start=0
    while start < len(text):
        part=text[start:start+chunk_size].strip()
        if part: result.append(part)
        start += chunk_size-overlap
    return result

def upsert_documents(records: list[dict[str, Any]]) -> int:
    chunks=[]
    for record in records:
        source=str(record.get("source", "unknown"))
        for i, part in enumerate(chunk_text(record.get("text", ""))):
            page_match = re.search(r"\[PDF (?:OCR )?PAGE (\d+)\]", part)
            chunks.append({"text":part,"source":source,"chunk_index":i,
                           "page_number":int(page_match.group(1)) if page_match else None,
                           **{k:v for k,v in record.items() if k not in {"text","source"}}})
    if not chunks: return 0
    ensure_collection()
    vectors=encode_documents([r["text"] for r in chunks])
    points=[]
    for r, vector in zip(chunks, vectors):
        stable=f"{r['source']}:{r['chunk_index']}:{r['text']}"
        uid=str(uuid.UUID(hashlib.sha256(stable.encode('utf-8')).hexdigest()[:32]))
        payload={k:v for k,v in r.items() if isinstance(v,(str,int,float,bool))}
        points.append(models.PointStruct(id=uid,vector=vector,payload=payload))
    # Delete prior chunks for the same source names, making re-ingestion idempotent.
    sources=sorted({p.payload["source"] for p in points})
    for source in sources:
        get_client().delete(COLLECTION_NAME, points_selector=models.FilterSelector(
            filter=models.Filter(must=[models.FieldCondition(key="source",match=models.MatchValue(value=source))])))
    get_client().upsert(collection_name=COLLECTION_NAME,points=points,wait=True)
    return len(points)

def search(query: str, limit: int = TOP_K, source: str | None = None) -> list[dict[str,Any]]:
    ensure_collection()
    query_filter = None
    if source:
        query_filter = models.Filter(must=[models.FieldCondition(
            key="source", match=models.MatchValue(value=source))])
    # Note: Qdrant Local (embedded path mode) performs exact brute-force cosine
    # search and ignores HNSW search_params. HNSW config is retained for server-mode
    # parity and compatibility checks.
    response=get_client().query_points(collection_name=COLLECTION_NAME,query=encode_query(query),limit=min(limit, TOP_K),
        query_filter=query_filter,with_payload=True)
    return [{"text":p.payload.get("text",""),"source":p.payload.get("source","unknown"),
             "score":float(p.score),"metadata":p.payload} for p in response.points]

def collection_info() -> dict:
    ensure_collection(); info=get_client().get_collection(COLLECTION_NAME)
    return {"collection":COLLECTION_NAME,"points_count":info.points_count,"vectors":EMBEDDING_DIM,
            "hnsw_m":QDRANT_HNSW_M,"ef_search":QDRANT_EF_SEARCH,
            "ef_construct":QDRANT_EF_CONSTRUCT}


def delete_source(source: str) -> None:
    """Delete all indexed chunks associated with one exact source identifier."""
    ensure_collection()
    get_client().delete(collection_name=COLLECTION_NAME, points_selector=models.FilterSelector(
        filter=models.Filter(must=[models.FieldCondition(
            key="source", match=models.MatchValue(value=source))])), wait=True)
