import argparse
from dataclasses import asdict
from hashlib import sha256
import fcntl
import json
from pathlib import Path

import chromadb
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from documents import load_chunks


PROJECT_ROOT = Path(__file__).parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
INDEX_DIR = PROJECT_ROOT / ".chroma"
MODEL_NAME = "BAAI/bge-small-zh-v1.5"
INDEX_VERSION = 1
RERANK_MODEL = "BAAI/bge-reranker-base"
RERANK_CANDIDATES = 10


def search(query: str, top_k: int) -> list[tuple[dict, str]]:
    chunks = load_chunks(KNOWLEDGE_DIR)
    if not chunks:
        return []

    snapshot = json.dumps(
        [INDEX_VERSION, MODEL_NAME, [asdict(chunk) for chunk in chunks]],
        ensure_ascii=False,
        sort_keys=True,
    )
    collection_name = "knowledge-" + sha256(snapshot.encode("utf-8")).hexdigest()[:48]
    ids = [f"{chunk.source}:{chunk.number}" for chunk in chunks]
    model = TextEmbedding(model_name=MODEL_NAME, threads=2)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with (INDEX_DIR / "index.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        client = chromadb.PersistentClient(path=str(INDEX_DIR))
        collection = client.get_or_create_collection(
            collection_name,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )
        if collection.count() != len(chunks):
            documents = [chunk.text for chunk in chunks]
            collection.upsert(
                ids=ids,
                documents=documents,
                embeddings=[vector.tolist() for vector in model.passage_embed(documents)],
                metadatas=[
                    {"source": chunk.source, "section": chunk.section, "number": chunk.number}
                    for chunk in chunks
                ],
            )

        results = collection.query(
            query_embeddings=[vector.tolist() for vector in model.query_embed(query)],
            n_results=min(top_k, len(chunks)),
            include=["documents", "metadatas"],
        )
    return list(zip(results["metadatas"][0], results["documents"][0]))


def search_reranked(query: str, top_k: int) -> list[tuple[dict, str]]:
    candidates = search(query, top_k=max(top_k, RERANK_CANDIDATES))
    if len(candidates) < 2:
        return candidates[:top_k]

    reranker = TextCrossEncoder(model_name=RERANK_MODEL, threads=2)
    scores = reranker.rerank(query, [text for _, text in candidates])
    ranked = sorted(zip(scores, candidates, strict=True), key=lambda item: item[0], reverse=True)
    return [candidate for _, candidate in ranked[:top_k]]


def main() -> None:
    parser = argparse.ArgumentParser(description="检索模拟制造业知识库")
    parser.add_argument("query")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--rerank", action="store_true", help="用 CrossEncoder 二次排序")
    args = parser.parse_args()
    if not args.query.strip() or args.top_k < 1:
        parser.error("问题不能为空，且 --top-k 至少为 1")

    retrieve = search_reranked if args.rerank else search
    for metadata, document in retrieve(args.query, args.top_k):
        print(f"{metadata['source']} · {metadata['section']} · #{metadata['number']}")
        print(document)
        print()


if __name__ == "__main__":
    main()
