# Módulo: models — define estructuras de datos usadas en todo el pipeline
from dataclasses import dataclass, field
from typing import List, Dict, Optional


# Paper obtenido de arXiv, con metadatos mínimos
@dataclass
class Paper:
    id: str
    title: str
    summary: str
    authors: List[str]
    url: str
    published: str


# Resultado del filtro rápido de relevancia
@dataclass
class QuickFilter:
    relevance_score: float
    relevance_reason: str


# Resultado del análisis profundo del paper
@dataclass
class Analysis:
    summary: str
    contribution: str
    prerequisites: List[str] = field(default_factory=list)
    recommendations: Dict[str, List[Dict[str, str]]] = field(default_factory=dict)  # por nivel


# Registro final listo para persistencia (Sheets/CSV)
@dataclass
class Record:
    topic: str
    level: str
    paper_title: str
    paper_url: str
    score: float
    reason: str
    summary: str
    contribution: str
    prerequisites: List[str]
    recommendations: Dict[str, List[Dict[str, str]]]