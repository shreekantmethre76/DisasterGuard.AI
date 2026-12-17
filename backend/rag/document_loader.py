
import pymupdf
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

KNOWLEDGE_BASE = BASE_DIR / "knowledge_base"

SOURCE_URLS = {
    "general/nidm_disaster_guidelines.pdf": (
        "https://www.nidm.mha.gov.in/PDF/IEC/SZ_NIDM25.pdf"
    )
}


def load_documents():

    documents = []

    pdf_files = sorted(
        KNOWLEDGE_BASE.rglob("*.pdf")
    )

    if not pdf_files:
        raise FileNotFoundError(
            "No PDFs found in knowledge_base."
        )

    for pdf_path in pdf_files:

        relative_path = pdf_path.relative_to(
            KNOWLEDGE_BASE
        ).as_posix()

        category = pdf_path.parent.name

        with pymupdf.open(pdf_path) as pdf:

            for page_number, page in enumerate(pdf, start=1):

                text = page.get_text(sort=True).strip()

                if not text:
                    continue

                documents.append({
                    "text": text,
                    "source": pdf_path.name,
                    "source_path": relative_path,
                    "source_url": SOURCE_URLS.get(relative_path),
                    "page": page_number,
                    "category": category
                })

    if not documents:
        raise ValueError("No readable PDF text found.")

    return documents


if __name__ == "__main__":

    documents = load_documents()

    print("Documents loaded:", len(documents))

    print(
        "Total characters:",
        sum(len(doc["text"]) for doc in documents)
    )

    print("\nFirst page preview:\n")
    print(documents[0]["text"][:500])
