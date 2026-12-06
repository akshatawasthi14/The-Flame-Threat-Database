from app.config import gemini_settings
from google import genai
from google.genai import types
import importlib.metadata as md

model, api_key = gemini_settings()

print("Model:", model)
print("API key loaded:", bool(api_key))

for package in ["google-genai", "httpx", "httpx2"]:
    try:
        print(package, md.version(package))
    except md.PackageNotFoundError:
        print(package, "not installed")

try:
    with genai.Client(
        api_key=api_key,
        vertexai=False,
        http_options=types.HttpOptions(timeout=30000)
    ) as client:
        response = client.models.embed_content(
            model=model,
            contents="Connection test",
            config=types.EmbedContentConfig(output_dimensionality=768)
        )
    print("GEMINI TEST: SUCCESS")
    print("Vector dimensions:", len(response.embeddings[0].values))
except Exception as exc:
    print("GEMINI TEST: FAILED")
    print("Exception:", type(exc).__module__ + "." + type(exc).__name__)
    print("Details:", str(exc)[:500])
