from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

embedding = model.encode(
    "Customer payment failed due to insufficient balance"
)

print(len(embedding))