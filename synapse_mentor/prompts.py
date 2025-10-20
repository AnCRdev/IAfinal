# Módulo: prompts — estructura de prompts para respuestas en JSON estricto
from textwrap import dedent

# Prompt para filtro rápido: pide relevancia (score y razón)

def quick_filter_prompt(topic: str, title: str, abstract: str) -> str:
    return dedent(f"""
    Eres un asistente de investigación. Evalúa la relevancia del paper respecto al tema.

    Tema: {topic}
    Título: {title}
    Abstract: {abstract}

    Devuelve un JSON estricto con las claves:
    - relevance_score: número entre 0.0 y 1.0
    - relevance_reason: breve explicación

    Formato:
    {{"relevance_score": 0.83, "relevance_reason": "..."}}
    """)

# Prompt para análisis profundo: resumen, contribución, prerrequisitos y recomendaciones por nivel

def deep_analysis_prompt(topic: str, level: str, title: str, abstract: str) -> str:
    return dedent(f"""
    Actúa como mentor académico. Analiza el paper y genera guía de aprendizaje.

    Tema: {topic}
    Nivel del usuario: {level}
    Título: {title}
    Abstract: {abstract}

    Devuelve un JSON estricto con las claves:
    - summary: resumen detallado del paper
    - contribution: contribución principal del estudio
    - prerequisites: lista de conceptos necesarios (strings)
    - recommendations: objeto con claves por nivel (principiante, intermedio, experto).
      Cada nivel debe ser una lista de objetos con: title, type (tutorial/survey/textbook/paper),
      link (si conoces una fuente confiable, p.ej. arXiv o libro), reason.

    Ejemplo de formato:
    {{
      "summary": "...",
      "contribution": "...",
      "prerequisites": ["probabilidad", "álgebra lineal"],
      "recommendations": {{
        "principiante": [{{"title":"Introducción a ML","type":"tutorial","link":"","reason":"..."}}],
        "intermedio": [],
        "experto": []
      }}
    }}
    """)