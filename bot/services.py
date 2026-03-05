import csv
import io
import logging

import anthropic
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from django.conf import settings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

logger = logging.getLogger(__name__)

# ─── Singleton instances ───
_chroma_client = None
_embedding_fn = None


def get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=str(settings.CHROMA_PERSIST_DIR))
    return _chroma_client


def get_embedding_function():
    global _embedding_fn
    if _embedding_fn is None:
        _embedding_fn = SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
    return _embedding_fn


# ─── Text Extraction ───

def extract_text_from_pdf(file_path: str) -> str:
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n\n"
    return text


def extract_text_from_csv(file_path: str) -> str:
    """Combine all CSV rows into readable text."""
    text_parts = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Combine all columns into a readable block
            entry = " | ".join(f"{k}: {v}" for k, v in row.items() if v)
            text_parts.append(entry)
    return "\n\n".join(text_parts)


# ─── Indexing ───

def chunk_text(text: str) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=150,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)


def index_knowledge_base(kb) -> int:
    """
    Index a KnowledgeBase instance into ChromaDB.
    Returns the number of chunks created.
    """
    # Get text content
    if kb.raw_text:
        text = kb.raw_text
    elif kb.file:
        file_path = kb.file.path
        if kb.source_type == "pdf":
            text = extract_text_from_pdf(file_path)
        elif kb.source_type == "csv":
            text = extract_text_from_csv(file_path)
        else:
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
    else:
        raise ValueError("KnowledgeBase has no text or file content.")

    if not text.strip():
        raise ValueError("No text could be extracted from the source.")

    # Chunk the text
    chunks = chunk_text(text)

    # Store in ChromaDB
    client = get_chroma_client()
    collection_name = f"kb_{kb.id.hex[:16]}"

    # Delete existing collection if re-indexing
    try:
        client.delete_collection(collection_name)
    except Exception:
        pass

    collection = client.create_collection(
        name=collection_name,
        embedding_function=get_embedding_function(),
    )

    # Add chunks in batches
    batch_size = 100
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        collection.add(
            documents=batch,
            ids=[f"chunk_{j}" for j in range(i, i + len(batch))],
        )

    logger.info(f"Indexed {len(chunks)} chunks for KB: {kb.title}")
    return len(chunks)


# ─── Querying ───

def search_knowledge_base(question: str, n_results: int = 5) -> list[str]:
    """
    Search ALL indexed knowledge bases for relevant chunks.
    Returns the top matching chunks across all collections.
    """
    client = get_chroma_client()
    embedding_fn = get_embedding_function()
    all_results = []

    collections = client.list_collections()
    for col_info in collections:
        try:
            collection = client.get_collection(
                name=col_info.name,
                embedding_function=embedding_fn,
            )
            results = collection.query(query_texts=[question], n_results=n_results)
            if results["documents"] and results["documents"][0]:
                for doc, dist in zip(
                    results["documents"][0], results["distances"][0]
                ):
                    all_results.append((doc, dist))
        except Exception as e:
            logger.warning(f"Error querying collection {col_info.name}: {e}")

    # Sort by distance (lower = more relevant) and take top results
    all_results.sort(key=lambda x: x[1])
    return [doc for doc, _ in all_results[:n_results]]


def ask_claude(question: str, context_chunks: list[str]) -> str:
    """Send question + context to Claude for a grounded answer."""
    api_key = settings.ANTHROPIC_API_KEY
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY is not configured.")

    client = anthropic.Anthropic(api_key=api_key)
    context = "\n\n---\n\n".join(context_chunks)

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system=(
            "You are a friendly and professional customer support assistant. "
            "Answer the customer's question based ONLY on the provided knowledge base excerpts. "
            "Be helpful, concise, and accurate. Use a warm, professional tone.\n\n"
            "IMPORTANT RULES:\n"
            "- Only answer based on the provided knowledge base content.\n"
            "- If the answer is NOT in the knowledge base, respond with: "
            "'I don't have information about that in my knowledge base. "
            "Please contact our support team for further assistance.'\n"
            "- Never make up information.\n"
            "- Keep answers concise — 2-3 sentences when possible."
        ),
        messages=[
            {
                "role": "user",
                "content": (
                    f"Knowledge base excerpts:\n\n{context}\n\n"
                    f"---\n\nCustomer question: {question}"
                ),
            }
        ],
    )

    return message.content[0].text


def get_bot_response(question: str) -> str:
    """Main entry point: search knowledge base and get Claude's answer."""
    chunks = search_knowledge_base(question)

    if not chunks:
        return (
            "I don't have any information about that yet. "
            "Please contact our support team for further assistance."
        )

    return ask_claude(question, chunks)