
import numpy as np

from backend.rag.vector_store import ResumeVectorStore


class ResumeRetriever:
    def __init__(self):
        self.store = ResumeVectorStore()

    def retrieve(self, resume_id, query_embedding, top_k=4):
        data = self.store.load(resume_id)

        chunks = data["chunks"]
        embeddings = np.asarray(data["embeddings"], dtype=np.float32)
        query = np.asarray(query_embedding, dtype=np.float32)

        if embeddings.size == 0 or len(chunks) == 0:
            return []

        # Embeddings are normalized by the embedding model.
        scores = embeddings @ query

        top_indices = np.argsort(scores)[::-1][:top_k]

        results = []

        for index in top_indices:
            results.append({
                "text": chunks[int(index)],
                "score": float(scores[index]),
            })

        return results
