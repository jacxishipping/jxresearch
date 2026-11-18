"""Tests for document extraction, chunking, taxonomy classification, and semantic search."""


from research_engine.core.storage import LocalObjectStorage
from research_engine.db.models import Document, DocumentChunk, Embedding
from research_engine.intelligence.base import EmbeddingProvider, EmbeddingResponse
from research_engine.intelligence.router import ModelRouter
from research_engine.knowledge.retrieval import semantic_search
from research_engine.processing.chunker import chunk_markdown
from research_engine.processing.classifier import TaxonomyClassifier
from research_engine.processing.extractor import process_raw_document


def test_html_extraction_code_blocks_and_chunking() -> None:
    html = """
    <html><head><title>Next.js App Router</title></head>
    <body>
      <h1>Server Components</h1>
      <p>React Server Components reduce client JavaScript bundle size significantly.</p>
      <pre><code class="language-tsx">export default async function Page() {
  return &lt;main&gt;Hello JX&lt;/main&gt;;
}</code></pre>
      <script>alert('xss')</script>
    </body></html>
    """
    processed = process_raw_document(html.encode("utf-8"), "text/html")
    assert processed.title == "Next.js App Router"
    assert "alert('xss')" not in processed.markdown
    assert len(processed.code_blocks) == 1
    assert processed.code_blocks[0].language == "tsx"
    assert processed.quality_score > 0.1

    chunks = chunk_markdown(processed.markdown)
    assert len(chunks) >= 1


def test_taxonomy_classifier_covers_ui_ux_and_frontend() -> None:
    clf = TaxonomyClassifier()
    res_b = clf.classify("Material Design 3 tokens and shadcn/ui Radix primitives with Tailwind CSS", "Design System")
    assert res_b.domain_code == "B"
    assert "Tailwind CSS" in res_b.matched_technologies

    res_c = clf.classify("Next.js SSR hydration and Vue.js composition API", "Frontend Rendering")
    assert res_c.domain_code == "C"


class DeterministicEmbedder(EmbeddingProvider):
    name = "ollama"

    def is_configured(self) -> bool:
        return True

    async def embed(self, texts: list[str], dimensions: int = 768) -> EmbeddingResponse:
        vectors = []
        for t in texts:
            v = [0.0] * dimensions
            v[0] = 1.0 if "hydration" in t.lower() else 0.1
            v[1] = 1.0 if "pgvector" in t.lower() else 0.1
            vectors.append(v)
        return EmbeddingResponse(vectors, "ollama", "nomic-embed-text", "1.0", dimensions, len(texts) * 5)


async def test_semantic_search_ranks_matching_vector(db_manager, storage: LocalObjectStorage) -> None:
    router = ModelRouter(providers={}, embedding_providers={"ollama": DeterministicEmbedder()})
    router.settings.embedding_provider = "ollama"

    async with db_manager.session_factory() as session:  # type: AsyncSession
        doc = Document(
            canonical_url="https://nextjs.org/docs/hydration",
            title="Next.js Hydration",
            content_type="text/markdown",
            language="en",
            content_hash="abc123",
            raw_storage_uri="local://doc1",
            license_spdx="MIT",
            license_category="training_eligible",
            domain_code="C",
            quality_score=0.9,
        )
        session.add(doc)
        await session.flush()

        c1 = DocumentChunk(document_id=doc.id, chunk_index=0, content_text="SSR hydration in Next.js", token_count=10, content_hash="h1")
        c2 = DocumentChunk(document_id=doc.id, chunk_index=1, content_text="pgvector HNSW index", token_count=10, content_hash="h2")
        session.add_all([c1, c2])
        await session.flush()

        emb_resp = await router.embed([c1.content_text, c2.content_text])
        session.add(Embedding(chunk_id=c1.id, model_provider="ollama", model_name="nomic-embed-text", model_version="1.0", dimensions=768, vector=emb_resp.vectors[0]))
        session.add(Embedding(chunk_id=c2.id, model_provider="ollama", model_name="nomic-embed-text", model_version="1.0", dimensions=768, vector=emb_resp.vectors[1]))
        await session.commit()

        hits = await semantic_search(session, "hydration", router=router, limit=5)
        assert len(hits) >= 1
        assert hits[0].chunk_id == c1.id
