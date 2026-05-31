"""
Query rewriting utilities for hybrid retrieval.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class QueryRewriter:
    """Rule-based query rewriter for BM25 and semantic retrieval."""

    keyword_expansions: Dict[str, str] | None = None

    def __post_init__(self) -> None:
        """Initialize default keyword expansions if not provided."""
        if self.keyword_expansions is None:
            self.keyword_expansions = {
                # Constitutional Law
                "standing": "injury-in-fact concrete particularized causation redressability ripeness mootness case or controversy",
                "equal protection": "Fourteenth Amendment strict scrutiny suspect classification race national origin intermediate gender legitimacy rational basis",
                "free speech": "First Amendment content-based content-neutral public forum prior restraint overbreadth vagueness",
                # Contracts
                "contract formation": "mutual assent offer acceptance consideration Mirror Image Rule mailbox rule UCC common law",
                "promissory estoppel": "detrimental reliance promise consideration substitute material benefit",
                # Criminal Law
                "search and seizure": "Fourth Amendment reasonable expectation of privacy warrant exception probable cause stop and frisk Terry stop consent",
                # Property
                "recording act": "notice race race-notice BFP bona fide purchaser recording deed title priority",
                # Torts
                "negligence": "duty standard of care breach actual cause but-for proximate causation damages res ipsa loquitur negligence per se",
                # Evidence
                "hearsay": "out of court statement truth of the matter asserted exemption exclusion party opponent admission present sense excited utterance business records dying declaration",
                # Civil Procedure
                "jurisdiction": "personal jurisdiction minimum contacts subject matter diversity complete citizenship federal question venue"
            }

    def rewrite(self, query: str) -> Dict[str, str]:
        """
        Return different queries for different retrievers.

        Returns:
            Dictionary with keys:
            - original: original user query
            - bm25_query: expanded for keyword-based retrieval
            - semantic_query: cleaned for semantic embedding search
        """
        base = query.strip()
        bm25_query = self._expand_for_keyword(base)
        semantic_query = self._clean_for_semantic(base)
        return {
            "original": base,
            "bm25_query": bm25_query,
            "semantic_query": semantic_query,
        }

    def _expand_for_keyword(self, query: str) -> str:
        """Expand query with keyword variants for BM25."""
        q_lower = query.lower()
        additions: list[str] = []

        for phrase, extra in (self.keyword_expansions or {}).items():
            if phrase in q_lower:
                additions.append(extra)

        if not additions:
            return query

        return query + " " + " ".join(additions)

    def _clean_for_semantic(self, query: str) -> str:
        """Clean query for semantic search by removing politeness/fluff."""
        q = query.strip()
        lower = q.lower()
        for prefix in (
            "please explain ",
            "explain ",
            "can you explain ",
            "what do you mean by ",
            "what is meant by ",
        ):
            if lower.startswith(prefix):
                q = q[len(prefix) :]
                break

        q = q.rstrip(" ?")
        return q.strip()
