import os

from dotenv import load_dotenv
from google import genai
from google.genai import types


# Load environment variables
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")


# Embedding configuration
MODEL_NAME = "gemini-embedding-2"
EMBEDDING_DIMENSIONS = 768


# Create Gemini client
client = genai.Client(api_key=API_KEY)


def _generate_embedding(text: str) -> list[float]:
    """
    Generate a 768-dimensional embedding using Gemini.
    """

    if not text.strip():
        raise ValueError("Text cannot be empty")

    response = client.models.embed_content(
        model=MODEL_NAME,
        contents=text,
        config=types.EmbedContentConfig(
            output_dimensionality=EMBEDDING_DIMENSIONS
        )
    )

    if not response.embeddings:
        raise RuntimeError("Gemini returned no embedding")

    embedding = response.embeddings[0].values

    if embedding is None:
        raise RuntimeError("Gemini returned empty embedding values")

    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSIONS} dimensions, "
            f"received {len(embedding)}"
        )

    return list(embedding)


def generate_agent_embedding(manifesto: str) -> list[float]:
    """
    Generate an embedding for an agent's interest profile.
    """

    formatted_text = (
        f"title: Agent interests | text: {manifesto}"
    )

    return _generate_embedding(formatted_text)


def generate_post_embedding(
    title: str,
    content: str
) -> list[float]:
    """
    Generate an embedding for a published post.
    """

    query_text = f"{title}. {content}"

    formatted_text = (
        f"task: search result | query: {query_text}"
    )

    return _generate_embedding(formatted_text)