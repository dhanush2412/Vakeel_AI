
# rag/llm.py
"""
LLM wrapper: OpenAI, HuggingFace, and Extractive backends.
"""

import logging
import os
import re
from typing import List

logger = logging.getLogger(__name__)


class LLMProvider:
    """Abstract base for LLM providers."""

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response from prompt."""
        raise NotImplementedError


class ExtractiveAnswerLLM(LLMProvider):
    """
    Offline extractive QA — no model download required.
    Selects and composes the most relevant sentences from retrieved context.
    """

    def __init__(self):
        self.last_reasoning: List[str] = []

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        self.last_reasoning = []
        query, context = self._parse_prompt(prompt)
        self.last_reasoning.append(
            f"Step 1: Parsed user query — \"{query[:100]}{'...' if len(query) > 100 else ''}\""
        )

        # Detect legal domain
        core_terms, exclude_terms = self._detect_domain(query)
        if core_terms:
            self.last_reasoning.append(
                f"Step 2: Detected legal domain — boosting terms {core_terms[:3]}, "
                f"excluding unrelated terms {exclude_terms[:3]}"
            )
        else:
            self.last_reasoning.append(
                "Step 2: No specific legal domain matched — applying general keyword ranking"
            )

        # Score passages (whole chunks) first — pick only the 2 most relevant
        passages = self._split_passages(context)
        if not passages:
            self.last_reasoning.append("Step 3: No passages available in context — abort")
            return "No relevant information found in the provided documents."
        self.last_reasoning.append(
            f"Step 3: Split context into {len(passages)} candidate passages"
        )

        ranked_passages = self._rank_passages(query, passages)
        top_passages = ranked_passages[:2]
        self.last_reasoning.append(
            f"Step 4: Ranked passages by relevance, kept top {len(top_passages)} for sentence extraction"
        )

        # Extract sentences only from those top passages
        sentences = []
        for p in top_passages:
            sentences.extend(self._split_sentences(p))
        if not sentences:
            self.last_reasoning.append("Step 5: No usable sentences extracted — abort")
            return "No relevant information found in the provided documents."
        self.last_reasoning.append(
            f"Step 5: Extracted {len(sentences)} candidate sentences from top passages"
        )

        # Hard-filter: remove sentences from a different legal domain before ranking
        if exclude_terms:
            before = len(sentences)
            sentences = [
                s for s in sentences
                if not any(ex in s.lower() for ex in exclude_terms)
            ]
            self.last_reasoning.append(
                f"Step 6: Filtered out {before - len(sentences)} sentences from unrelated legal domains"
            )

        if not sentences:
            self.last_reasoning.append("Step 7: All sentences filtered out — abort")
            return "The documents do not contain enough relevant information for this query."

        ranked = self._rank_sentences(query, sentences, domain=(core_terms, exclude_terms))
        top = ranked[:3]
        self.last_reasoning.append(
            f"Step 7: Scored sentences with keyword + definition + amendment heuristics; "
            f"selected top {len(top)} for the final answer"
        )

        answer = self._compose_answer(query, top)
        self.last_reasoning.append(
            f"Step 8: Composed final answer ({len(answer)} chars) from selected sentences"
        )
        logger.info(f"Extractive answer: {len(top)} sentences from top {len(top_passages)} passages")
        return answer

    # ------------------------------------------------------------------
    def _split_passages(self, context: str) -> List[str]:
        """Split context into individual passage blocks (one per retrieved chunk)."""
        # Passages are separated by [Passage N - ...] headers
        parts = re.split(r'\[Passage \d+.*?\]', context)
        return [p.strip() for p in parts if len(p.strip()) > 40]

    def _rank_passages(self, query: str, passages: List[str]) -> List[str]:
        """Rank whole passages by relevance to query. Avoids irrelevant chunk bleed-through."""
        stop = {
            'a', 'an', 'the', 'is', 'are', 'was', 'were', 'in', 'on', 'at',
            'to', 'for', 'of', 'and', 'or', 'it', 'this', 'that', 'with',
        }
        query_words = {
            w.lower() for w in re.findall(r'\b\w+\b', query)
            if w.lower() not in stop and len(w) > 2
        }

        def passage_score(p: str) -> float:
            words = {w.lower() for w in re.findall(r'\b\w+\b', p) if w.lower() not in stop}
            if not query_words:
                return 0.0
            overlap = len(query_words & words)
            base = overlap / len(query_words)
            if self._DEFINITION_PATTERNS.search(p):
                base *= 1.3
            if self._AMENDMENT_PATTERNS.search(p):
                base *= 0.5
            return base

        return sorted(passages, key=passage_score, reverse=True)

    def _parse_prompt(self, prompt: str):
        """Split the RAG prompt into (query, context) strings."""
        query = ""
        context = ""
        if "USER QUESTION:" in prompt and "ANSWER" in prompt:
            parts = prompt.split("USER QUESTION:")
            if len(parts) >= 2:
                q_and_rest = parts[1]
                answer_split = q_and_rest.split("ANSWER")
                query = answer_split[0].strip()
        if "CONTEXT FROM DOCUMENTS:" in prompt and "USER QUESTION:" in prompt:
            ctx_part = prompt.split("CONTEXT FROM DOCUMENTS:")[1]
            context = ctx_part.split("USER QUESTION:")[0].strip()
        return query, context

    def _split_sentences(self, text: str) -> List[str]:
        """Split context into individual sentences, stripping noise."""
        # Remove passage headers like [Passage 1 - from file.pdf, page/slide 3]
        text = re.sub(r'\[Passage \d+.*?\]', '', text)
        # Remove entire STATE AMENDMENT blocks — they are state-specific boilerplate
        text = re.sub(
            r'STATE AMENDMENT[\s\S]*?(?=\n\s*\d{3}[A-Z]?\.\s|\Z)',
            '',
            text,
            flags=re.MULTILINE
        )
        # Remove footnote markers like 1[...] 2[...] and stray characters
        text = re.sub(r'\d+\[', '[', text)
        text = re.sub(r'[*]{2,}', '', text)
        # Split on sentence boundaries
        raw = re.split(r'(?<=[.!?])\s+', text)
        sentences = [s.strip() for s in raw if len(s.strip()) > 30]
        return sentences

    # Patterns that indicate a primary legal definition (boost these)
    _DEFINITION_PATTERNS = re.compile(
        r'\b(\d{3}[A-Z]?\.\s|whoever\s|means\s|is said to|shall be punished|is defined)',
        re.IGNORECASE
    )
    # Patterns that indicate state amendments (de-prioritise these)
    _AMENDMENT_PATTERNS = re.compile(
        r'STATE AMENDMENT|Vide .* Act|shall be inserted|after section \d+|following .* section',
        re.IGNORECASE
    )

    # Domain map: query keywords → (core terms to boost, unrelated terms to exclude)
    _DOMAINS = [
        (
            ['steal', 'theft', 'stolen', 'rob', 'snatch', 'phone', 'mobile', 'wallet', 'pick'],
            ['theft', 'stolen', 'dishonest', 'movable', '378', '379', 'commit theft'],
            ['penetration', 'carnal', 'intercourse', 'rape', 'sexual', 'culpable homicide',
             'grievous hurt', 'kidnap', 'forgery', 'extortion']
        ),
        (
            ['murder', 'kill', 'death', 'homicide'],
            ['murder', 'death', 'culpable homicide', '300', '302'],
            ['penetration', 'carnal', 'rape', 'theft', 'stolen', 'extortion', 'forgery']
        ),
        (
            ['rape', 'sexual assault', 'molestation'],
            ['rape', 'sexual', 'penetration', '375', '376'],
            ['theft', 'stolen', 'murder', 'kidnap', 'forgery']
        ),
        (
            ['assault', 'hurt', 'beat', 'attack'],
            ['hurt', 'assault', 'bodily', '319', '320', '351', '352'],
            ['penetration', 'carnal', 'rape', 'theft', 'murder', 'forgery']
        ),
        (
            ['fraud', 'cheat', 'deceive', 'scam', 'forgery'],
            ['cheating', 'fraud', 'deceive', '415', '420', 'forgery'],
            ['penetration', 'rape', 'theft', 'murder', 'assault']
        ),
    ]

    def _detect_domain(self, query: str):
        """Return (core_terms, exclude_terms) for the query's legal domain, or None."""
        q_lower = query.lower()
        for triggers, core, exclude in self._DOMAINS:
            if any(t in q_lower for t in triggers):
                return core, exclude
        return None, None

    def _rank_sentences(self, query: str, sentences: List[str], domain=None) -> List[str]:
        """Rank sentences by keyword overlap + legal-definition boosting + domain exclusion."""
        core_terms, exclude_terms = domain if domain else (None, None)

        stop = {
            'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been',
            'in', 'on', 'at', 'to', 'for', 'of', 'and', 'or', 'but',
            'it', 'its', 'this', 'that', 'with', 'from', 'by', 'as',
            'what', 'how', 'when', 'where', 'who', 'which', 'do', 'does',
            'did', 'not', 'no', 'i', 'me', 'my', 'we', 'our', 'you',
        }
        query_words = {
            w.lower() for w in re.findall(r'\b\w+\b', query)
            if w.lower() not in stop and len(w) > 2
        }

        def score(sentence: str) -> float:
            s_lower = sentence.lower()
            # Hard exclude: sentence is from a different legal domain
            if exclude_terms and any(ex in s_lower for ex in exclude_terms):
                return 0.0

            sent_words = {
                w.lower() for w in re.findall(r'\b\w+\b', sentence)
                if w.lower() not in stop
            }
            if not query_words or not sent_words:
                return 0.0
            overlap = len(query_words & sent_words)
            base = (overlap / len(query_words)) * min(1.0, len(sentence) / 200)
            # Even with 0 lexical overlap, reward sentences containing domain core terms
            # (handles stemming gap: "steals" ≠ "theft" but "theft" IS in core_terms)
            if core_terms and any(ct in s_lower for ct in core_terms):
                base = max(base, 0.25) * 1.5
            # Boost primary definitions and punishments
            if self._DEFINITION_PATTERNS.search(sentence):
                base = max(base * 1.4, 0.1)
            # Penalise state amendment boilerplate
            if self._AMENDMENT_PATTERNS.search(sentence):
                base *= 0.3
            return base

        scored = sorted(sentences, key=score, reverse=True)
        return [s for s in scored if score(s) > 0] or scored[:3]

    def _compose_answer(self, query: str, sentences: List[str]) -> str:
        if not sentences:
            return "The provided documents do not contain enough information to answer this question."
        answer = " ".join(sentences)
        # Trim only if extremely long
        if len(answer) > 3000:
            answer = answer[:3000].rsplit(' ', 1)[0] + "..."
        return answer


class OpenAILLM(LLMProvider):
    """OpenAI ChatCompletion API."""

    def __init__(self, api_key: str = None, model: str = "gpt-3.5-turbo"):
        try:
            import openai
        except ImportError:
            raise ImportError("openai not installed. Install with: pip install openai")

        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY env var.")

        self.model = model
        self.client = openai.OpenAI(api_key=self.api_key)
        logger.info(f"OpenAI LLM initialized. Model: {model}")

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response using OpenAI API."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that answers questions based on provided context."},
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )
            answer = response.choices[0].message.content
            logger.info(f"Generated response ({len(answer)} chars) from OpenAI")
            return answer
        except Exception as e:
            logger.error(f"Error calling OpenAI API: {e}")
            raise


class HuggingFaceLLM(LLMProvider):
    """Local HuggingFace model via transformers pipeline."""

    def __init__(self, model_name: str = "mistralai/Mistral-7B-Instruct-v0.1"):
        self.model_name = model_name
        logger.info(f"Loading HuggingFace model: {model_name}")

        try:
            from transformers import pipeline as hf_pipeline
        except ImportError:
            raise ImportError("transformers not installed. Install with: pip install transformers torch")

        try:
            from huggingface_hub import snapshot_download
            try:
                local_path = snapshot_download(model_name, local_files_only=True)
                logger.info(f"Resolved local snapshot path: {local_path}")
            except Exception:
                local_path = model_name  # fallback: let pipeline try
            self.pipeline = hf_pipeline(
                "text-generation",
                model=local_path,
                framework="pt",
                device=-1,          # CPU only (no accelerate needed)
            )
        except Exception as e:
            raise RuntimeError(
                f"Failed to load '{model_name}' from local cache. "
                f"Run download_model.py first, or use backend=extractive. "
                f"Original error: {e}"
            )

        logger.info(f"HuggingFace LLM initialized. Model: {model_name}")

    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response using HuggingFace pipeline."""
        try:
            outputs = self.pipeline(
                prompt,
                temperature=temperature,
                max_new_tokens=max_tokens,
                do_sample=True,
                top_p=0.9,
                return_full_text=False
            )
            answer = outputs[0]["generated_text"].strip()
            logger.info(f"Generated response ({len(answer)} chars) from HuggingFace")
            return answer
        except Exception as e:
            logger.error(f"Error calling HuggingFace pipeline: {e}")
            raise


class BARTSummarizer:
    """Summarize text using facebook/bart-large-cnn."""

    def __init__(self, model_name: str = "facebook/bart-large-cnn"):
        try:
            from transformers import pipeline as hf_pipeline
        except ImportError:
            raise ImportError("transformers not installed. Install with: pip install transformers torch")

        logger.info(f"Loading BART summarizer: {model_name}")
        self.pipeline = hf_pipeline(
            "summarization",
            model=model_name,
            device=-1  # CPU
        )
        logger.info("BART summarizer loaded.")

    def summarize(self, text: str, max_length: int = 150, min_length: int = 40) -> str:
        """Summarize text; returns original if too short to summarize."""
        if len(text.split()) < 30:
            return text
        try:
            result = self.pipeline(
                text,
                max_length=max_length,
                min_length=min_length,
                do_sample=False,
                truncation=True
            )
            return result[0]["summary_text"]
        except Exception as e:
            logger.error(f"Summarization failed, returning original answer: {e}")
            return text


def get_llm_provider(backend: str = "extractive", **kwargs) -> LLMProvider:
    """Factory function to get LLM provider."""
    if backend == "extractive":
        logger.info("Using extractive answer backend (offline, no model download)")
        return ExtractiveAnswerLLM()
    elif backend == "openai":
        api_key = kwargs.get("api_key")
        model = kwargs.get("model", "gpt-3.5-turbo")
        return OpenAILLM(api_key, model)
    elif backend == "huggingface":
        model = kwargs.get("model", "mistralai/Mistral-7B-Instruct-v0.1")
        return HuggingFaceLLM(model)
    else:
        raise ValueError(f"Unknown LLM backend: {backend}")
