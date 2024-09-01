import chromadb
from chromadb import EmbeddingFunction, Documents, Embeddings
from sentence_transformers import SentenceTransformer

from config import config


class MyEmbeddingFunction(EmbeddingFunction):
    def __init__(self):
        self.model = SentenceTransformer(str(config.PRE_TRAINED_DIR / 'bge-base-zh'))

    def __call__(self, input: Documents) -> Embeddings:
        return self.model.encode(input, normalize_embeddings=True).tolist()


class ChromaRepository:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))

    def _get_collection(self, collection_name):
        return self.client.get_or_create_collection(collection_name, embedding_function=MyEmbeddingFunction())

    def get_std_name_by_synonym(self, entity_type, synonym):
        collection = self._get_collection(entity_type)
        result = collection.query(
            query_texts=[synonym],  # Chroma will embed this for you
            n_results=1  # how many results to return
        )
        std_name = result['documents'][0][0]
        distance = result['distances'][0][0]
        return std_name, distance

    def add_std_names(self, collection_name, documents, ids):
        collection = self._get_collection(collection_name)
        ids = [str(id) for id in ids]
        collection.add(documents=documents, ids=ids)
