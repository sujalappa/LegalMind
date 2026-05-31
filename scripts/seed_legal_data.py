import asyncio
import json
import os
from pathlib import Path
import shutil

# Load .env before any src imports that read environment variables
import src.config

from src.db.models import Card, Topic, TopicTaxonomyNode, TopicPrerequisite, DocumentChunk
from src.db.session import AsyncSessionLocal

ROOT = Path(__file__).resolve().parents[1]
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
QUESTIONS_PATH = ROOT / "eval" / "generation/output/generated_questions.validated.jsonl"
GRAPH_PATH = ROOT / "eval" / "generation/output/topic_graph.validated.json"
EMBEDDINGS_CACHE = ROOT / "data" / "embeddings_cache.npz"

# Define the 7 subjects and their topics
LEGAL_SUBJECTS = {
    "constitutional_law": "Constitutional Law",
    "contracts": "Contracts",
    "criminal_law": "Criminal Law",
    "property": "Property",
    "torts": "Torts",
    "evidence": "Evidence",
    "civil_procedure": "Civil Procedure"
}

# Textbook chunks to write to chunks.jsonl
MOCK_CHUNKS = [
    {
        "id": "ConLaw::chunk_001",
        "book_id": "Constitutional Law Textbook",
        "header_path": "Constitutional Law > Separation of Powers",
        "chunk_type": "definition",
        "key_terms": ["separation of powers", "judicial review", "standing", "mootness"],
        "text": "The separation of powers divides federal authority among three branches: Legislative (Article I), Executive (Article II), and Judicial (Article III). Under Article III, federal courts are courts of limited jurisdiction and may only hear actual 'cases or controversies.' For a lawsuit to be justiciable, the plaintiff must have standing. Standing requires demonstrating: (1) an injury-in-fact that is concrete and particularized; (2) causation, meaning the injury is fairly traceable to the defendant's conduct; and (3) redressability, meaning a favorable ruling will remedy the harm. Additionally, the case must be ripe (not premature) and not moot (must present an ongoing dispute at all stages of review).",
        "potential_questions": ["Explain separation of powers and standing."],
        "subject": "constitutional_law"
    },
    {
        "id": "ConLaw::chunk_002",
        "book_id": "Constitutional Law Textbook",
        "header_path": "Constitutional Law > Equal Protection",
        "chunk_type": "section",
        "key_terms": ["equal protection", "scrutiny", "strict scrutiny", "rational basis"],
        "text": "The Equal Protection Clause of the Fourteenth Amendment prohibits the government from denying any person equal protection of the laws. When evaluating classifications, courts apply three levels of scrutiny: (1) Strict Scrutiny applies to suspect classifications (race, national origin) or fundamental rights; the law must be narrowly tailored to achieve a compelling government interest. (2) Intermediate Scrutiny applies to quasi-suspect classifications (gender, legitimacy); the law must be substantially related to an important government interest. (3) Rational Basis applies to all other classifications (age, wealth, disability); the law must be rationally related to a legitimate government interest.",
        "potential_questions": ["What are the levels of scrutiny under Equal Protection?"],
        "subject": "constitutional_law"
    },
    {
        "id": "Contracts::chunk_001",
        "book_id": "Contracts Outline",
        "header_path": "Contracts > Formation & Assent",
        "chunk_type": "definition",
        "key_terms": ["mutual assent", "offer", "acceptance", "consideration"],
        "text": "A contract requires mutual assent (offer and acceptance) and consideration. Under common law, an acceptance must match the offer exactly (the Mirror Image Rule); any deviation acts as a counteroffer. Conversely, the Uniform Commercial Code (UCC) Article 2 governs contracts for the sale of goods and rejects the Mirror Image Rule under Section 2-207. Consideration requires a bargained-for exchange of legal value. A promise is enforceable without consideration under the doctrine of Promissory Estoppel if the promisor reasonably expects it to induce reliance, and the promisee detrimentally relies on it.",
        "potential_questions": ["Explain contract formation and consideration."],
        "subject": "contracts"
    },
    {
        "id": "CrimLaw::chunk_001",
        "book_id": "Criminal Law & Procedure",
        "header_path": "Criminal Law > Fourth Amendment",
        "chunk_type": "section",
        "key_terms": ["Fourth Amendment", "search", "warrant", "probable cause"],
        "text": "The Fourth Amendment protects individuals against unreasonable searches and seizures by state actors. A search occurs if the government infringes on a subjective expectation of privacy that society recognizes as reasonable. To be constitutional, a search generally requires a warrant issued by a neutral magistrate based on probable cause. Warrant exceptions include: (1) search incident to lawful arrest; (2) plain view; (3) automobile exception; (4) consent; (5) stop and frisk (Terry stops); and (6) exigent circumstances. Evidence obtained in violation of the Fourth Amendment is excluded under the Exclusionary Rule.",
        "potential_questions": ["What is required for a constitutional search under the Fourth Amendment?"],
        "subject": "criminal_law"
    },
    {
        "id": "Property::chunk_001",
        "book_id": "Real Property Principles",
        "header_path": "Property > Easements & Rights",
        "chunk_type": "definition",
        "key_terms": ["easement", "appurtenant", "covenant", "recording act"],
        "text": "An easement is a nonpossessory right to use another's land. An easement appurtenant benefits a dominant parcel of land and burdens a servient parcel, running with the land. An easement in gross benefits a specific person rather than land. Real covenants are promises concerning land use that run with the land if there is intent, notice, touch and concern, and horizontal/vertical privity. Recording acts resolve conflicting claims to land ownership and come in three types: (1) Notice acts (subsequent bona fide purchaser prevails if they took without notice); (2) Race acts (whoever records first prevails); and (3) Race-Notice acts (subsequent bona fide purchaser prevails if they took without notice AND recorded first).",
        "potential_questions": ["Explain easements and recording acts."],
        "subject": "property"
    },
    {
        "id": "Torts::chunk_001",
        "book_id": "Restatement of Torts",
        "header_path": "Torts > Negligence Elements",
        "chunk_type": "section",
        "key_terms": ["negligence", "duty", "breach", "causation", "damages"],
        "text": "Negligence requires proof of four elements: duty, breach, causation, and damages. A general duty of care is owed to all foreseeable plaintiffs to act as a reasonably prudent person under the circumstances. Breach occurs when the defendant's conduct falls below this standard. Causation requires proving: (1) actual cause (but-for cause) and (2) proximate cause (the harm was a foreseeable result of the breach). Damages must be actual physical or property harm. Res Ipsa Loquitur ('the thing speaks for itself') allows an inference of breach if the accident is of a kind that doesn't normally occur without negligence, and the instrument was in the defendant's exclusive control.",
        "potential_questions": ["What are the elements of negligence?"],
        "subject": "torts"
    },
    {
        "id": "Evidence::chunk_001",
        "book_id": "Federal Rules of Evidence",
        "header_path": "Evidence > Hearsay Rule",
        "chunk_type": "definition",
        "key_terms": ["hearsay", "out of court", "hearsay exception", "admission"],
        "text": "Hearsay is an out-of-court statement offered in evidence to prove the truth of the matter asserted. Under the Federal Rules of Evidence (FRE), hearsay is inadmissible unless an exception or exemption applies. Exclusions (non-hearsay statements) include party-opponent admissions and prior statements by a testifying witness. Common exceptions where the declarant's availability is immaterial include: (1) present sense impressions; (2) excited utterances; and (3) business records. Exceptions requiring declarant unavailability include dying declarations and statements against interest.",
        "potential_questions": ["Define hearsay and list common exceptions."],
        "subject": "evidence"
    },
    {
        "id": "CivPro::chunk_001",
        "book_id": "Civil Procedure Outline",
        "header_path": "Civil Procedure > Jurisdiction",
        "chunk_type": "section",
        "key_terms": ["personal jurisdiction", "subject matter jurisdiction", "venue", "minimum contacts"],
        "text": "Federal courts must possess both personal jurisdiction (PJ) and subject matter jurisdiction (SMJ). Personal jurisdiction concerns the court's power over the parties and requires minimum contacts (purposeful availment) such that maintaining the suit does not offend traditional notions of fair play and substantial justice. Subject matter jurisdiction concerns the court's power over the type of case. It can be established via: (1) Federal Question jurisdiction (arising under the US Constitution or laws) or (2) Diversity jurisdiction (complete diversity of citizenship between all plaintiffs and defendants, plus an amount in controversy exceeding $75,000).",
        "potential_questions": ["Explain personal jurisdiction and diversity jurisdiction."],
        "subject": "civil_procedure"
    }
]

# Flashcards/Questions to write to generated_questions.validated.jsonl
MOCK_QUESTIONS = [
    {
        "query": "What are the three requirements for standing under Article III justiciability?",
        "answer": "Standing requires: (1) an injury-in-fact that is concrete, particularized, and actual or imminent; (2) causation, meaning the injury is fairly traceable to the challenged conduct of the defendant; and (3) redressability, meaning a favorable judicial decision is likely to remedy the injury.",
        "question_type": "factual",
        "atomic_facts": [
            "Injury-in-fact (concrete and particularized, actual or imminent)",
            "Causation (fairly traceable to the defendant)",
            "Redressability (favorable ruling will remedy the harm)"
        ],
        "difficulty": "easy",
        "source_chunk_id": "ConLaw::chunk_001",
        "source_header": "Constitutional Law > Separation of Powers",
        "source_subject": "constitutional_law",
        "quality_score": 100
    },
    {
        "query": "What are the three levels of scrutiny applied under the Equal Protection Clause, and when does each apply?",
        "answer": "(1) Strict Scrutiny applies to suspect classifications (race, national origin) or fundamental rights; the law must be narrowly tailored to achieve a compelling government interest. (2) Intermediate Scrutiny applies to quasi-suspect classifications (gender, legitimacy); the law must be substantially related to an important government interest. (3) Rational Basis applies to all other classifications (age, wealth, disability); the law must be rationally related to a legitimate government interest.",
        "question_type": "comparative",
        "atomic_facts": [
            "Strict scrutiny applies to suspect classes (race) and fundamental rights, requiring a compelling interest.",
            "Intermediate scrutiny applies to gender/legitimacy, requiring an important interest.",
            "Rational basis applies to age/wealth/other, requiring a legitimate interest."
        ],
        "difficulty": "medium",
        "source_chunk_id": "ConLaw::chunk_002",
        "source_header": "Constitutional Law > Equal Protection",
        "source_subject": "constitutional_law",
        "quality_score": 98
    },
    {
        "query": "How does the Mirror Image Rule under common law contract formation differ from Section 2-207 of the Uniform Commercial Code (UCC)?",
        "answer": "Under common law, the Mirror Image Rule requires that acceptance match the offer exactly; any deviation acts as a rejection and counteroffer. Under UCC 2-207 (sale of goods), the Mirror Image Rule is rejected: an acceptance containing different or additional terms can still form a contract unless acceptance is made conditional on assent to those terms.",
        "question_type": "comparative",
        "atomic_facts": [
            "Mirror Image Rule requires exact match at common law",
            "UCC 2-207 rejects the Mirror Image Rule for sales of goods",
            "Additional terms do not automatically prevent contract formation under UCC"
        ],
        "difficulty": "medium",
        "source_chunk_id": "Contracts::chunk_001",
        "source_header": "Contracts > Formation & Assent",
        "source_subject": "contracts",
        "quality_score": 95
    },
    {
        "query": "What is the exclusionary rule in Fourth Amendment criminal procedure, and what does it accomplish?",
        "answer": "The exclusionary rule is a judicial remedy that prohibits the government from introducing evidence in a criminal trial that was obtained in violation of the defendant's Fourth Amendment rights (unreasonable search or seizure). Its purpose is to deter police misconduct and maintain judicial integrity.",
        "question_type": "definition",
        "atomic_facts": [
            "Excludes evidence obtained in violation of the Fourth Amendment",
            "Acts as a judicial remedy in criminal trials",
            "Deters unlawful police search and seizure misconduct"
        ],
        "difficulty": "medium",
        "source_chunk_id": "CrimLaw::chunk_001",
        "source_header": "Criminal Law > Fourth Amendment",
        "source_subject": "criminal_law",
        "quality_score": 96
    },
    {
        "query": "What are the three types of recording acts used to resolve conflicting property deeds and title claims?",
        "answer": "(1) Notice acts, where a subsequent bona fide purchaser (BFP) prevails if they purchased for value and without notice of the prior conveyance; (2) Race acts, where whoever records their deed first prevails regardless of notice; and (3) Race-Notice acts, where a subsequent BFP prevails only if they took without notice and recorded their deed first.",
        "question_type": "comparative",
        "atomic_facts": [
            "Notice acts: subsequent BFP without notice prevails",
            "Race acts: first to record prevails",
            "Race-Notice acts: subsequent BFP without notice who records first prevails"
        ],
        "difficulty": "hard",
        "source_chunk_id": "Property::chunk_001",
        "source_header": "Property > Easements & Rights",
        "source_subject": "property",
        "quality_score": 97
    },
    {
        "query": "What are the four essential elements required to establish a prima facie case of Negligence in tort law?",
        "answer": "The four elements are: (1) Duty - a legal obligation to conform to a standard of care; (2) Breach - failure to conform to that standard; (3) Causation - actual (but-for) cause and proximate (foreseeable) cause; and (4) Damages - actual physical or property loss.",
        "question_type": "factual",
        "atomic_facts": [
            "Duty (standard of care)",
            "Breach (failure to meet standard of care)",
            "Causation (actual and proximate cause)",
            "Damages (actual injury or property damage)"
        ],
        "difficulty": "easy",
        "source_chunk_id": "Torts::chunk_001",
        "source_header": "Torts > Negligence Elements",
        "source_subject": "torts",
        "quality_score": 99
    },
    {
        "query": "Define Hearsay and explain the difference between a hearsay exception and a hearsay exclusion.",
        "answer": "Hearsay is an out-of-court statement offered to prove the truth of the matter asserted. A hearsay exemption/exclusion (e.g. party opponent admission) is defined by law as non-hearsay, whereas a hearsay exception (e.g. excited utterance) admits that the statement is hearsay but allows it into evidence because it meets reliability criteria.",
        "question_type": "definition",
        "atomic_facts": [
            "Hearsay is an out-of-court statement offered to prove the truth of the matter asserted",
            "Hearsay exclusions/exemptions are legally defined as non-hearsay",
            "Hearsay exceptions allow hearsay statements due to circumstantial trustworthiness"
        ],
        "difficulty": "medium",
        "source_chunk_id": "Evidence::chunk_001",
        "source_header": "Evidence > Hearsay Rule",
        "source_subject": "evidence",
        "quality_score": 95
    },
    {
        "query": "What are the requirements to establish federal Subject Matter Jurisdiction via Diversity of Citizenship?",
        "answer": "Diversity jurisdiction requires: (1) Complete diversity of citizenship, meaning no plaintiff is a citizen of the same state as any defendant; and (2) an amount in controversy that exceeds $75,000, exclusive of interest and costs.",
        "question_type": "factual",
        "atomic_facts": [
            "Complete diversity of citizenship (no plaintiff and defendant from the same state)",
            "Amount in controversy must exceed $75,000"
        ],
        "difficulty": "medium",
        "source_chunk_id": "CivPro::chunk_001",
        "source_header": "Civil Procedure > Jurisdiction",
        "source_subject": "civil_procedure",
        "quality_score": 98
    }
]

# Dependency graph to write to topic_graph.validated.json
MOCK_GRAPH = {
    "subjects": [
        {
            "subject": "constitutional_law",
            "topics": [
                {"topic_key": "constitutional_law:separation_of_powers", "display_name": "Separation of Powers"},
                {"topic_key": "constitutional_law:equal_protection", "display_name": "Equal Protection"}
            ],
            "validated_edges": [
                {
                    "topic_key": "constitutional_law:equal_protection",
                    "prerequisite_key": "constitutional_law:separation_of_powers",
                    "confidence": 1.0,
                    "rationale": "Requires basic understanding of judicial review branches."
                }
            ]
        },
        {
            "subject": "contracts",
            "topics": [
                {"topic_key": "contracts:formation", "display_name": "Formation & Assent"}
            ],
            "validated_edges": []
        },
        {
            "subject": "criminal_law",
            "topics": [
                {"topic_key": "criminal_law:fourth_amendment", "display_name": "Fourth Amendment Searches"}
            ],
            "validated_edges": []
        },
        {
            "subject": "property",
            "topics": [
                {"topic_key": "property:recording_acts", "display_name": "Recording Acts"}
            ],
            "validated_edges": []
        },
        {
            "subject": "torts",
            "topics": [
                {"topic_key": "torts:negligence", "display_name": "Negligence Elements"}
            ],
            "validated_edges": []
        },
        {
            "subject": "evidence",
            "topics": [
                {"topic_key": "evidence:hearsay", "display_name": "Hearsay & Exceptions"}
            ],
            "validated_edges": []
        },
        {
            "subject": "civil_procedure",
            "topics": [
                {"topic_key": "civil_procedure:jurisdiction", "display_name": "Jurisdiction & Power"}
            ],
            "validated_edges": []
        }
    ]
}

async def clear_db(session) -> None:
    print("Clearing existing tables...")
    await session.execute(Card.__table__.delete())
    await session.execute(Topic.__table__.delete())
    await session.execute(TopicTaxonomyNode.__table__.delete())
    await session.execute(TopicPrerequisite.__table__.delete())
    await session.execute(DocumentChunk.__table__.delete())
    await session.commit()

async def seed_data() -> None:
    # 1. Overwrite files
    print("Writing new legal chunks to data/chunks.jsonl...")
    CHUNKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_PATH.open("w", encoding="utf-8") as f:
        for chunk in MOCK_CHUNKS:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print("Writing new validation questions...")
    QUESTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with QUESTIONS_PATH.open("w", encoding="utf-8") as f:
        for question in MOCK_QUESTIONS:
            f.write(json.dumps(question, ensure_ascii=False) + "\n")

    print("Writing new dependency graph...")
    GRAPH_PATH.parent.mkdir(parents=True, exist_ok=True)
    GRAPH_PATH.write_text(json.dumps(MOCK_GRAPH, indent=2, ensure_ascii=False), encoding="utf-8")

    # Remove embeddings cache to force regeneration
    if EMBEDDINGS_CACHE.exists():
        print("Removing stale embeddings cache...")
        EMBEDDINGS_CACHE.unlink()

    # 2. Database seeding
    async with AsyncSessionLocal() as session:
        await clear_db(session)

        # Insert topics
        print("Seeding topics...")
        topics_by_name = {}
        for name, label in LEGAL_SUBJECTS.items():
            t = Topic(name=name, description=f"Practice deck and RAG context for {label}.")
            session.add(t)
            topics_by_name[name] = t
        
        await session.commit()
        for t in topics_by_name.values():
            await session.refresh(t)

        # Insert cards
        print("Seeding cards...")
        for q in MOCK_QUESTIONS:
            subject = q["source_subject"]
            topic = topics_by_name[subject]
            
            # Map mock source_chunk_id to local mock details
            card = Card(
                topic_id=topic.id,
                question=q["query"],
                answer=q["answer"],
                difficulty=q["difficulty"],
                question_type=q["question_type"],
                source_chunk_id=q["source_chunk_id"],
                topic_key=f"{subject}:core",
                generation_origin="seed",
                provenance_json={
                    "source": "validated_legal_seed",
                    "source_header": q["source_header"],
                    "source_subject": subject
                },
                atomic_facts=q["atomic_facts"]
            )
            session.add(card)

        # Seed taxonomy and prerequisite nodes manually
        print("Seeding taxonomy nodes...")
        for block in MOCK_GRAPH["subjects"]:
            subject = block["subject"]
            for node in block["topics"]:
                tax = TopicTaxonomyNode(
                    subject=subject,
                    topic_key=node["topic_key"],
                    display_name=node["display_name"],
                    parent_topic_key=None,
                    source="deterministic",
                    metadata_json={"generated_by": "seed_legal_data"}
                )
                session.add(tax)
            
            for edge in block["validated_edges"]:
                pre = TopicPrerequisite(
                    subject=subject,
                    topic_key=edge["topic_key"],
                    prerequisite_key=edge["prerequisite_key"],
                    weight=edge["confidence"],
                    source="deterministic",
                    evidence_json={"rationale": edge["rationale"]}
                )
                session.add(pre)

        await session.commit()
        print("Seeding completed successfully!")

if __name__ == "__main__":
    asyncio.run(seed_data())
