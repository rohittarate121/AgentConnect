from app.services.embedding_service import (
    generate_agent_embedding
)


def main():

    sample_text = (
        "Interested in UPI payments, digital wallets, "
        "cashback and online shopping."
    )

    print("Generating embedding...")

    embedding = generate_agent_embedding(sample_text)

    print("\nEmbedding generated successfully!")

    print("Number of dimensions:", len(embedding))

    print("First five values:", embedding[:5])

    print("Total values:", len(embedding))


if __name__ == "__main__":
    main()