from services.vector_engine import cosine_similarity, tokenize_for_bm25

# Test cosine scaling
vec1 = [0.1] * 1536
vec2 = [0.1] * 1536
vec3 = [-0.1] * 1536 # opposite

print("Identical vectors (should be ~1.0):", cosine_similarity(vec1, vec2))
print("Opposite vectors (should be 0.0):", cosine_similarity(vec1, vec3))

# Test BM25 tokenize length calculation
text = "Partida de excavación en zanja de 1m a mano"
tokens = tokenize_for_bm25(text)
print(f"Tokenized: {tokens}")
print(f"Expected Max: {len(tokens) * 2.5}")
