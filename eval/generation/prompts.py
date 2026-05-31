"""
Prompt templates for QA generation and quality review from textbook chunks.
"""

import json

from typing import List, Optional

from src.rag.index import ChunkRecord


def _summarize_neighbor(chunk: ChunkRecord) -> str:
    """
    Build a short, human-readable summary for a neighboring chunk.
    """
    prefix = f"{chunk.header_path} ({chunk.chunk_type})"
    snippet = chunk.text[:300].replace("\n", " ")
    if len(chunk.text) > 300:
        snippet += "..."
    return f"{prefix}: {snippet}"


def build_qa_generation_prompt(
    chunk: ChunkRecord,
    num_questions: int = 2,
    prev_chunk: Optional[ChunkRecord] = None,
    next_chunk: Optional[ChunkRecord] = None,
) -> str:
    """
    Build a prompt for generating questions from a chunk.

    Args:
        chunk: The chunk to generate questions from
        num_questions: Number of questions to generate (1-3)
        prev_chunk: Optional previous chunk in logical order
        next_chunk: Optional next chunk in logical order

    Returns:
        Formatted prompt string
    """
    # Truncate text to avoid context limits
    text_snippet = chunk.text[:1500].replace("\n", " ")
    if len(chunk.text) > 1500:
        text_snippet += "..."

    key_terms_str = ", ".join(chunk.key_terms[:10]) if chunk.key_terms else "N/A"

    # Optional heuristic question hints derived during preprocessing.
    potential_qs = getattr(chunk, "potential_questions", None) or []
    potential_qs_str = ""
    if potential_qs:
        joined = "\n".join(f"- {q}" for q in potential_qs[:3])
        potential_qs_str = (
            "\nHere are example questions this chunk is well-suited to answer:\n"
            f"{joined}\n"
        )

    # Optional local context from neighboring chunks
    context_lines: List[str] = []
    if prev_chunk is not None:
        context_lines.append("- Previous chunk: " + _summarize_neighbor(prev_chunk))
    if next_chunk is not None:
        context_lines.append("- Next chunk: " + _summarize_neighbor(next_chunk))
    context_block = ""
    if context_lines:
        context_block = (
            "\nThis chunk appears in the following local context:\n"
            + "\n".join(context_lines)
            + "\n"
        )

    # Suggest question types based on chunk_type
    question_type_hints = {
        "definition": "deep conceptual questions (why the concept matters, trade-offs, and failure implications)",
        "algorithm": "procedural deep-dive questions (steps, edge cases, complexity, and practical constraints)",
        "protocol": "mechanism and comparison questions (how it works, why design choices exist, and protocol trade-offs)",
        "section": "conceptual and applied questions (reasoning, comparisons, and practical behavior)",
    }
    suggested_types = question_type_hints.get(
        chunk.chunk_type,
        "conceptual, procedural, comparative, and interview-oriented factual questions",
    )

    prompt = f"""You are generating questions for a Bar Exam preparation system covering Constitutional Law, Contracts, Criminal Law, Property, Torts, Evidence, and Civil Procedure.

Given this textbook chunk:

**Header:** {chunk.header_path}
**Type:** {chunk.chunk_type}
**Key Terms:** {key_terms_str}
{context_block}{potential_qs_str}**Text:**
{text_snippet}

Generate {num_questions} high-quality questions that:
1. Test understanding of the core concepts and legal rules in this chunk
2. Are appropriate for bar exam essay or multiple choice prep (NOT context-specific like "according to the given text" or "as used in describing X")
3. Have clear, concise answers (2-4 sentences)
4. Are standalone questions that could be asked on a real exam without referencing the textbook

IMPORTANT RULES:
- Avoid textbook-framing phrases (e.g., "according to the given text", "as used in describing", "define the term as used in").
- Avoid shallow prompts like "What is law?" or single-term definition drills with no depth.
- At least half of the questions must require reasoning about rules, exceptions, multi-factor tests, or practical applications to facts.
- Prefer prompts that test rule applications and exceptions, not first-day basics.

Focus on generating {suggested_types} that this chunk itself can answer completely.

For each question, provide:
- query: The question text (natural language, as a student would ask in an interview)
- answer: A complete answer (2-4 sentences) that accurately explains the concept
- question_type: One of [definition, procedural, comparative, factual]
- atomic_facts: List of 2-4 key facts that the answer should cover
- difficulty: One of [easy, medium, hard] based on exam difficulty
- bar_exam_relevance_score: An integer from 0-100 rating how likely this question is to be asked on a real bar exam. Score 0-30 for questions that are too context-specific or obscure. Score 70-100 for questions that test highly-tested rules and exceptions.

Return ONLY valid JSON, no markdown formatting, no code blocks:
{{
  "questions": [
    {{
      "query": "...",
      "answer": "...",
      "question_type": "...",
      "atomic_facts": ["...", "..."],
      "difficulty": "...",
      "bar_exam_relevance_score": 85
    }}
  ]
}}

Here are annotated examples of the quality we expect:

Example 1 (Strong keep - tests rules and exceptions, score ~90):
{{
  "query": "What are the requirements for a valid dying declaration exception to the hearsay rule?",
  "answer": "A dying declaration is admissible if the declarant is unavailable, the statement is made under a belief of certain and impending death, and the statement concerns the cause or circumstances of what the declarant believed to be their impending death. In federal court, it is only admissible in homicide prosecutions and civil cases.",
  "question_type": "procedural",
  "atomic_facts": ["Declarant is unavailable", "Belief of certain and impending death", "Concerns cause or circumstances of impending death", "Only in homicide or civil cases in federal court"],
  "difficulty": "medium",
  "bar_exam_relevance_score": 92
}}

Example 2 (Borderline rewrite - concept is valid but framing is too shallow, score ~55):
{{
  "query": "What is hearsay?",
  "answer": "Hearsay is an out of court statement offered to prove the truth of the matter asserted.",
  "question_type": "definition",
  "atomic_facts": ["Out of court statement", "Offered to prove the truth of the matter asserted"],
  "difficulty": "easy",
  "bar_exam_relevance_score": 55
}}
Note: This would be improved by asking "What constitutes a 'statement' for the purposes of the hearsay rule, and how does nonverbal conduct factor into this?" to elicit deeper reasoning.

Example 3 (Reject - too generic for bar exam, score ~25):
{{
  "query": "What is a contract?",
  "answer": "A contract is an agreement between two or more parties that is enforceable by law.",
  "question_type": "definition",
  "atomic_facts": ["Agreement between parties", "Enforceable by law"],
  "difficulty": "easy",
  "bar_exam_relevance_score": 25
}}
Note: This is a first-day fundamentals question with no depth. Rejected.
"""

    return prompt


def build_qa_review_prompt(
    *,
    chunk: ChunkRecord,
    candidate_questions: list[dict],
    min_score: int = 70,
    allow_rewrite: bool = True,
) -> str:
    """
    Build prompt for second-pass LLM review of generated questions.
    """
    chunk_text = chunk.text[:1200].replace("\n", " ")
    if len(chunk.text) > 1200:
        chunk_text += "..."

    candidates_json = json.dumps(candidate_questions, ensure_ascii=False, indent=2)
    rewrite_instruction = (
        "For `decision: rewrite`, include a fully rewritten question object in `revised`."
        if allow_rewrite
        else "Do not rewrite. Use only keep/reject decisions."
    )

    return f"""You are a senior bar exam grader reviewing generated study questions.

Goal:
- Keep only questions that match real bar exam depth.
- Reject shallow foundation prompts (e.g., "What is law?") and textbook-style phrasing.
- Prefer rule application, multi-factor tests, exceptions, and practical legal reasoning questions.
- Important: do NOT reject a question only because it starts with "What is".
  Some definition prompts are valid exam questions (e.g., hearsay exceptions, strict liability).
  Judge by exam relevance and depth of expected answer, not prefix patterns.
- Be harsh and conservative: if uncertain, reject.
- Assume study time is limited; keep only questions likely to be asked on the real bar exam.

Source chunk:
- Header: {chunk.header_path}
- Type: {chunk.chunk_type}
- Key terms: {", ".join(chunk.key_terms[:12]) if chunk.key_terms else "N/A"}
- Text snippet: {chunk_text}

Candidate questions JSON:
{candidates_json}

Rubric (0-100):
- 90-100: Strong exam question with depth and legal reasoning.
- 75-89: Good exam question, minor wording issues.
- 60-74: Borderline, can be salvaged with rewrite.
- 0-59: Too shallow/trivial/off-topic for the bar exam.

Rules:
1. Evaluate each candidate by `index`.
2. `decision` must be one of: keep, rewrite, reject.
3. A question can be kept only if score >= {min_score}.
4. {rewrite_instruction}
5. If rewritten, keep the concept answerable from the source chunk.
6. Rewritten object schema must include:
   - query
   - answer
   - question_type in [definition, procedural, comparative, factual]
   - atomic_facts (2-4 items)
   - difficulty in [easy, medium, hard]

Return ONLY JSON:
{{
  "results": [
    {{
      "index": 0,
      "decision": "keep|rewrite|reject",
      "score": 0,
      "reasons": ["..."],
      "revised": {{
        "query": "...",
        "answer": "...",
        "question_type": "procedural",
        "atomic_facts": ["...", "..."],
        "difficulty": "medium"
      }}
    }}
  ]
}}
"""


def build_bulk_qa_scoring_prompt(
    *,
    candidate_questions: list[dict],
    min_score: int = 70,
    allow_rewrite: bool = False,
) -> str:
    """
    Build a prompt for bulk interview scoring of existing question sets.
    """
    candidates_json = json.dumps(candidate_questions, ensure_ascii=False, indent=2)
    rewrite_rule = (
        "If decision is rewrite, return a full `revised` object with the same schema."
        if allow_rewrite
        else "Do not rewrite. Use only keep or reject."
    )

    return f"""You are evaluating legal questions for bar exam preparation quality.

Task:
- Score each candidate question for whether it would realistically be tested on the bar exam.
- Use score 0-100 and assign decision keep/rewrite/reject.
- Be concept-aware, not keyword-biased:
  - "What is hearsay?" can be valid when expected answer includes nuances and exceptions.
  - "What is a tort?" is usually too generic for exam depth unless contextualized.
- Prefer questions about multi-factor tests, exceptions, specific elements of crimes/torts, and rule applications.
- Reject textbook-only phrasing or trivia.
- Be strict: keep only high-confidence exam questions; if unsure, reject.
- Treat acceptance budget as scarce: only retain questions likely to appear in real testing.

Quality rubric:
- 90-100: strong exam question, highly relevant and deep.
- 75-89: good exam question, minor issues.
- 60-74: borderline; may be rewritten.
- 0-59: weak, generic, trivial, or off-target.

Strong keep signals:
- canonical exam concept plus exceptions (hearsay exceptions, strict scrutiny, dormant commerce clause, adverse possession).
- rule application/exception/element framing that tests understanding beyond rote definitions.

Strong reject signals:
- chapter-introduction recall or broad textbook framing.
- generic 1L basics without testing nuance.
- questions unlikely to be tested even if factually correct.

Constraints:
1. Process by `index`.
2. Keep only if score >= {min_score}.
3. {rewrite_rule}
4. Reasons should be brief and concrete.
5. Return only valid JSON.

Input candidates:
{candidates_json}

Output format:
{{
  "results": [
    {{
      "index": 0,
      "decision": "keep|rewrite|reject",
      "score": 0,
      "reasons": ["..."],
      "revised": {{
        "query": "...",
        "answer": "...",
        "question_type": "definition|procedural|comparative|factual",
        "difficulty": "easy|medium|hard",
        "atomic_facts": ["...", "..."]
      }}
    }}
  ]
}}

Scoring anchor examples for calibration:

Anchor 1 (score 92, decision: keep):
Question: "Explain the difference between a vested remainder subject to open and a contingent remainder."
Reasoning: Tests property rule definitions, distinguishing between nuances, and real exam relevance. Strong keep.

Anchor 2 (score 68, decision: rewrite):
Question: "What is negligence?"
Reasoning: Valid concept but framing is too shallow. Would be improved by asking about the specific elements required to prove negligence or duty of care standards. Borderline rewrite.

Anchor 3 (score 35, decision: reject):
Question: "Name the branches of government."
Reasoning: Pure memorization with no analytical depth. Not tested as a standalone question. Reject.
"""
