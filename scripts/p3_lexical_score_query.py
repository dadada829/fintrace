"""评分实验与生产复用同一保守词项压缩实现。"""

from app.rag.lexical_score import ScoreQuery, unique_or_score_query

__all__ = ["ScoreQuery", "unique_or_score_query"]
