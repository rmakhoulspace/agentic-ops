from ollama import AsyncClient

from rag.retriever import retrieve


MODEL = "qwen3:8b"


async def answer_rag(question: str) -> str:
    results = await retrieve(question)

    if not results:
        return "No relevant documentation was found."

    context = "\n\n".join(
        f"[Source: {result['source']}]\n{result['text']}"
        for result in results
    )

    prompt = f"""
Answer the user's question using ONLY the retrieved AgenticOps documentation.

If the documentation does not contain enough information, say so.
Do not invent policies or procedures.

Mention the source document when giving information.

Question:
{question}

Retrieved documentation:
{context}
"""

    response = await AsyncClient().chat(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
        think=False,
        options={
            "temperature": 0,
        },
    )

    print("\n[rag] retrieved:")
    for result in results:
        print(
            f"  {result['source']} "
            f"(score={result['score']:.3f})"
        )

    return response.message.content
