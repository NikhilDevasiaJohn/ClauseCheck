import argparse
from pathlib import Path

from dotenv import load_dotenv

from clausecheck.answer.answerer import OpenAILLM, answer_question
from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever
from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

PDF = Path("data/raw/arogya_sanjeevani_godigit.pdf")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=5, help="how many clauses to give the LLM")
    args = parser.parse_args()

    load_dotenv()  # puts OPENAI_API_KEY from .env into the environment
    retriever = Retriever(load_clauses(PDF), SentenceTransformerEmbedder(), CrossEncoderReranker())
    hits = retriever.search(args.question, k=args.k)
    print("Retrieved:", [h.clause.clause_id for h in hits])
    print(answer_question(args.question, hits, OpenAILLM()).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
