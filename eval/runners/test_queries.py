"""
Test queries for evaluating retrieval pipeline improvements.
Focuses on queries that previously returned noisy/irrelevant results.
"""

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class TestQuery:
    """A test query with expected relevant chunk types and negative examples."""

    query: str
    description: str
    relevant_chunk_types: List[str]  # chunk types that should be relevant
    negative_patterns: List[str]     # patterns that indicate irrelevant chunks
    expected_concepts: List[str]     # key concepts that should be found
    # Optional expectation: maximum number of noisy hits allowed in top‑k
    # (as detected via negative_patterns).
    max_noise_at_k: int | None = None
    # Optional expectation: at least this many chunks in the top‑k should have
    # one of these types (good for non‑definition queries like "explain", "compare").
    required_chunk_types: List[str] | None = None
    min_required_hits_at_k: int | None = None
    
    
# Test queries based on the legal RAG corpus
TEST_QUERIES = [
    TestQuery(
        query="requirements for Article III standing",
        description="Standing requirements - injury-in-fact, causation, redressability",
        relevant_chunk_types=["definition", "section"],
        negative_patterns=["contracts", "torts"],
        expected_concepts=["standing", "injury-in-fact", "causation", "redressability"],
        required_chunk_types=["definition"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="levels of scrutiny under Equal Protection Clause",
        description="Scrutiny levels - strict, intermediate, rational basis",
        relevant_chunk_types=["section", "definition"],
        negative_patterns=["hearsay", "negligence"],
        expected_concepts=["scrutiny", "strict", "intermediate", "rational basis"],
        required_chunk_types=["section"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="Mirror Image Rule vs UCC 2-207",
        description="Common law mirror image rule compared with UCC 2-207",
        relevant_chunk_types=["definition", "section"],
        negative_patterns=["exclusionary", "jurisdiction"],
        expected_concepts=["mirror image", "2-207", "acceptance", "goods"],
        required_chunk_types=["definition"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="Fourth Amendment exclusionary rule",
        description="Exclusionary rule and Fourth Amendment searches",
        relevant_chunk_types=["section", "definition"],
        negative_patterns=["contracts", "property"],
        expected_concepts=["exclusionary", "fourth amendment", "search", "warrant"],
        required_chunk_types=["section"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="types of recording acts property",
        description="Notice, Race, and Race-Notice recording acts",
        relevant_chunk_types=["definition", "section"],
        negative_patterns=["hearsay", "diversity"],
        expected_concepts=["notice", "race", "race-notice", "recording"],
        required_chunk_types=["definition"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="elements of prima facie case of negligence",
        description="Duty, breach, causation, damages in negligence",
        relevant_chunk_types=["section", "definition"],
        negative_patterns=["hearsay", "jurisdiction"],
        expected_concepts=["duty", "breach", "causation", "damages"],
        required_chunk_types=["section"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="hearsay exceptions and exclusions",
        description="Out-of-court statement offered to prove truth of matter asserted",
        relevant_chunk_types=["definition", "section"],
        negative_patterns=["standing", "diversity"],
        expected_concepts=["hearsay", "exception", "exclusion", "out-of-court"],
        required_chunk_types=["definition"],
        min_required_hits_at_k=1,
    ),
    TestQuery(
        query="requirements for diversity jurisdiction",
        description="Subject matter jurisdiction via complete diversity and amount in controversy",
        relevant_chunk_types=["section", "definition"],
        negative_patterns=["hearsay", "easement"],
        expected_concepts=["diversity", "citizenship", "controversy", "75,000"],
        required_chunk_types=["section"],
        min_required_hits_at_k=1,
    )
]


def get_test_queries() -> List[TestQuery]:
    """Return the test query set."""
    return TEST_QUERIES


def get_queries_by_subject(subject: str) -> List[TestQuery]:
    """Get queries for a specific subject."""
    subject_map = {
        "constitutional_law": ["standing", "scrutiny", "equal protection"],
        "contracts": ["mirror image", "2-207", "consideration"],
        "criminal_law": ["fourth amendment", "exclusionary"],
        "property": ["recording acts", "easement"],
        "torts": ["negligence", "res ipsa"],
        "evidence": ["hearsay"],
        "civil_procedure": ["diversity", "jurisdiction"]
    }
    
    if subject.lower() not in subject_map:
        return TEST_QUERIES
    
    keywords = subject_map[subject.lower()]
    return [
        q for q in TEST_QUERIES 
        if any(keyword in q.query.lower() for keyword in keywords)
    ]