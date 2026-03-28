
# rag/confidence.py
"""
Confidence scoring from retrieval results.
"""

import logging
from typing import List
import numpy as np

logger = logging.getLogger(__name__)


def compute_confidence(scores: List[float]) -> float:
    """
    Compute aggregate confidence from top-k retrieval scores.
    
    This function implements a weighted average approach where:
    1. Scores are already in [0, 1] range (similarity, where 1 = perfect match)
    2. Top-3 scores are weighted with exponential decay by rank
    3. Result is clamped to [0, 1]
    
    Formula:
        weight[i] = exp(-i / tau) where tau=2.0 (decay factor)
        confidence = sum(score[i] * weight[i]) / sum(weight[i]) for top-3
    
    Examples:
        - Single perfect match (score=1.0): confidence ≈ 1.0
        - No match (score=0.0): confidence ≈ 0.0
        - Mixed (scores=[0.9, 0.7, 0.5]): confidence ≈ 0.8
    
    Args:
        scores: list of similarity scores in [0, 1] where 1=perfect match
    
    Returns:
        confidence score in [0, 1]
    """
    if not scores or len(scores) == 0:
        logger.warning("No scores provided for confidence computation")
        return 0.0
    
    # Take top-3 scores (or fewer if available)
    top_scores = scores[:min(3, len(scores))]
    
    # Compute exponential decay weights
    # weight[0] = exp(0) = 1.0
    # weight[1] = exp(-1/2) ≈ 0.6
    # weight[2] = exp(-2/2) ≈ 0.37
    tau = 2.0  # decay factor
    weights = np.exp(-np.arange(len(top_scores)) / tau)
    
    # Weighted average
    confidence = np.average(top_scores, weights=weights)
    
    # Clamp to [0, 1]
    confidence = float(np.clip(confidence, 0.0, 1.0))
    
    logger.debug(f"Confidence computed: {confidence:.3f} from scores {top_scores}")
    return confidence


def is_low_confidence(confidence: float, threshold: float = 0.35) -> bool:
    """Check if confidence is below threshold."""
    return confidence < threshold