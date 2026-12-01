from sentence_transformers import SentenceTransformer, util

model = None


def get_model():
    global model

    if model is None:
        print("Loading AI model...")
        model = SentenceTransformer("all-MiniLM-L6-v2")
        print("AI model loaded successfully!")

    return model


def search_similar_questions(query, questions, limit=50):

    if not query.strip() or not questions:
        return []

    ai_model = get_model()

    documents = []

    for item in questions:
        question = item["question"] or ""
        answer = item["answer"] or ""

        documents.append(question + " " + answer)

    document_embeddings = ai_model.encode(
        documents,
        convert_to_tensor=True
    )

    query_embedding = ai_model.encode(
        query,
        convert_to_tensor=True
    )

    scores = util.cos_sim(
        query_embedding,
        document_embeddings
    )[0]

    ranked_indices = scores.argsort(
        descending=True
    ).cpu().tolist()

    results = []

    for index in ranked_indices[:limit]:
        results.append(questions[index])

    return results