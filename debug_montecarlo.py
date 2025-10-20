from synapse_mentor.monte_carlo import estimate_keyword_match_probability, estimate_relevance_monte_carlo

# Script de demostración del algoritmo de Monte Carlo
# Ejecuta una estimación simple de coincidencia de keywords sobre un texto.

def main():
    topic = "historia del peru"
    title = "Cronicas del Virreinato y legado Incaico en el Peru"
    abstract = (
        "Este estudio revisa fuentes coloniales y precolombinas para analizar la estructura "
        "política y económica del Virreinato del Perú y su relación con la cultura Inca."
    )

    # Usando el atajo basado en topic
    p_rel = estimate_relevance_monte_carlo(topic, title, abstract, trials=1000, sample_size=8)
    print("Probabilidad estimada (MC, topic->keywords):", round(p_rel, 3))

    # Usando keywords explícitas (inglés/español mezclado, se normaliza internamente)
    keywords = ["peru", "inca", "virreinato", "viceroyalty", "andean", "historia"]
    text = f"{title} {abstract}"
    p_kw = estimate_keyword_match_probability(text, keywords, trials=1000, sample_size=8)
    print("Probabilidad estimada (MC, keywords explícitas):", round(p_kw, 3))


if __name__ == "__main__":
    main()