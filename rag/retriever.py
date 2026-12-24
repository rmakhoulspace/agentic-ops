import math
from pathlib import Path

from ollama import AsyncClient

EMBED_MODEL = "nomic-embed-text"
DOCS_DIR = Path(__file__).parent / "docs"

def load_chunks() -> list[dict]:
    chunks = []

    for path in DOCS_DIR.glob("*.md"):
        text = path.read_text()

        # Simple parag-level chunking
        paragraphs = [
                paragraph.strip()
                for paragraph in text.split("\n\n")
                if paragraph.strip()
                ]

        for paragraph in paragraphs:
            chunks.append(
                    {
                        "source": path.name,
                        "text": paragraph,
                        }
                    )
    return chunks

def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))

    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)

async def retrieve(query: str, top_k: int = 3) -> list[dict]:
    chunks = load_chunks()

    if not chunks:
        return []
   
    client = AsyncClient()

    document_response = await client.embed(model = EMBED_MODEL, input = [chunk["text"] for chunk in chunks],)

    query_response = await client.embed(model = EMBED_MODEL, input = query,)

    query_embedding = query_response.embeddings[0]

    scored = []

    for chunk, embedding in zip(chunks, document_response.embeddings):
       score = cosine_similarity(query_embedding, embedding)

       scored.append({ **chunk, "score": score})

    scored.sort(key = lambda item: item["score"], reverse = True)

    return scored[:top_k]
