from synapse_mentor.pipeline import run_pipeline

if __name__ == "__main__":
    topic = "historia de Perú"
    registros = run_pipeline(topic=topic, level="principiante", max_results=10)
    print("Registros generados:", len(registros))
    for i, r in enumerate(registros, 1):
        print(i, r.paper_title[:80], "|", r.paper_url)