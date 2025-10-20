from synapse_mentor.arxiv_client import search_papers, _normalize_query_es_en

def main():
    topic = "teoria de la informacion"
    q = _normalize_query_es_en(topic)
    print("QUERY:")
    print(repr(q))
    print("\n---\n")
    papers = search_papers(topic, max_results=20)
    print("COUNT:", len(papers))
    for i, p in enumerate(papers, 1):
        print(f"{i}. {p.title}")

if __name__ == "__main__":
    main()