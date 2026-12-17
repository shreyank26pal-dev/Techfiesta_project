"""NetworkX Concept Dependency Graph service for EE01."""

from uuid import uuid4
import networkx as nx
from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.modules.ee01_learning.models import (
    LrnConcept,
    LrnConceptCOMap,
    LrnConceptEdge,
    LrnStudentMastery,
)
from app.modules.ee01_learning.schemas import (
    ConceptCOLinkDTO,
    ConceptEdgeDTO,
    ConceptGraphResponse,
    ConceptGraphUpdateRequest,
    ConceptNodeDTO,
    ResourceItem,
)
from app.shared.llm_client import llm_client


class _GeneratedConcept(BaseModel):
    name: str
    slug: str
    description: str
    co_code: str = "CO1"
    prerequisites: list[str] = Field(default_factory=list)


class _GeneratedGraphPayload(BaseModel):
    concepts: list[_GeneratedConcept]


def build_networkx_graph(db: Session, course_id: str) -> tuple[nx.DiGraph, dict[str, LrnConcept]]:
    """Load course concepts and prerequisite edges into an in-memory NetworkX DiGraph."""
    concepts = db.query(LrnConcept).filter(LrnConcept.course_id == course_id).all()
    edges = db.query(LrnConceptEdge).filter(LrnConceptEdge.course_id == course_id).all()

    graph = nx.DiGraph()
    by_id: dict[str, LrnConcept] = {}
    for c in concepts:
        by_id[c.id] = c
        graph.add_node(c.id, name=c.name, slug=c.slug, difficulty_base=c.difficulty_base)

    for e in edges:
        if e.prerequisite_concept_id in by_id and e.dependent_concept_id in by_id:
            graph.add_edge(e.prerequisite_concept_id, e.dependent_concept_id, strength=e.strength)

    return graph, by_id


def get_concept_graph(
    db: Session, course_id: str, student_id: str | None = None
) -> ConceptGraphResponse:
    """Return full concept graph, optionally enriched with a student's mastery scores."""
    concepts = db.query(LrnConcept).filter(LrnConcept.course_id == course_id).all()
    edges = db.query(LrnConceptEdge).filter(LrnConceptEdge.course_id == course_id).all()
    concept_ids = [c.id for c in concepts]
    co_maps = (
        db.query(LrnConceptCOMap).filter(LrnConceptCOMap.concept_id.in_(concept_ids)).all()
        if concept_ids
        else []
    )

    co_codes_by_concept: dict[str, list[str]] = {}
    for m in co_maps:
        co_codes_by_concept.setdefault(m.concept_id, []).append(m.co_code)

    mastery_by_concept: dict[str, LrnStudentMastery] = {}
    if student_id and concept_ids:
        rows = (
            db.query(LrnStudentMastery)
            .filter(
                LrnStudentMastery.student_id == student_id,
                LrnStudentMastery.concept_id.in_(concept_ids),
            )
            .all()
        )
        mastery_by_concept = {r.concept_id: r for r in rows}

    node_dtos = [
        ConceptNodeDTO(
            id=c.id,
            course_id=c.course_id,
            name=c.name,
            slug=c.slug,
            description=c.description,
            difficulty_base=c.difficulty_base,
            learning_resources=[ResourceItem.model_validate(r) for r in (c.learning_resources or [])],
            co_codes=sorted(set(co_codes_by_concept.get(c.id, []))),
            mastery_score=mastery_by_concept[c.id].mastery_score if c.id in mastery_by_concept else None,
            provenance=mastery_by_concept[c.id].provenance if c.id in mastery_by_concept else "PREDICTED",
        )
        for c in concepts
    ]

    return ConceptGraphResponse(
        course_id=course_id,
        nodes=node_dtos,
        edges=[
            ConceptEdgeDTO(
                id=e.id,
                prerequisite_concept_id=e.prerequisite_concept_id,
                dependent_concept_id=e.dependent_concept_id,
                strength=e.strength,
            )
            for e in edges
        ],
        co_links=[
            ConceptCOLinkDTO(
                concept_id=m.concept_id,
                co_id=m.co_id,
                co_code=m.co_code,
                relevance_weight=m.relevance_weight,
            )
            for m in co_maps
        ],
    )


def save_concept_graph(
    db: Session, course_id: str, payload: ConceptGraphUpdateRequest
) -> ConceptGraphResponse:
    """Validate DAG acyclicity with NetworkX and persist updated course concept graph."""
    test_graph = nx.DiGraph()
    node_ids = {n.id for n in payload.nodes}
    for n in payload.nodes:
        test_graph.add_node(n.id)
    for e in payload.edges:
        if e.prerequisite_concept_id not in node_ids or e.dependent_concept_id not in node_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_EDGE", "message": "Edge references unknown concept ID.", "details": {}}},
            )
        test_graph.add_edge(e.prerequisite_concept_id, e.dependent_concept_id)

    if not nx.is_directed_acyclic_graph(test_graph):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CYCLE_DETECTED", "message": "Concept prerequisite graph must be acyclic (DAG).", "details": {}}},
        )

    existing_ids = [c.id for c in db.query(LrnConcept).filter(LrnConcept.course_id == course_id).all()]
    if existing_ids:
        db.query(LrnConceptCOMap).filter(LrnConceptCOMap.concept_id.in_(existing_ids)).delete(synchronize_session=False)
    db.query(LrnConceptEdge).filter(LrnConceptEdge.course_id == course_id).delete(synchronize_session=False)
    db.query(LrnConcept).filter(LrnConcept.course_id == course_id).delete(synchronize_session=False)
    db.flush()

    for n in payload.nodes:
        db.add(
            LrnConcept(
                id=n.id,
                course_id=course_id,
                name=n.name,
                slug=n.slug,
                description=n.description,
                difficulty_base=n.difficulty_base,
                learning_resources=[r.model_dump() for r in n.learning_resources],
            )
        )
    for e in payload.edges:
        db.add(
            LrnConceptEdge(
                id=e.id or str(uuid4()),
                course_id=course_id,
                prerequisite_concept_id=e.prerequisite_concept_id,
                dependent_concept_id=e.dependent_concept_id,
                strength=e.strength,
            )
        )
    for link in payload.co_links:
        db.add(
            LrnConceptCOMap(
                id=str(uuid4()),
                concept_id=link.concept_id,
                co_id=link.co_id,
                co_code=link.co_code,
                relevance_weight=link.relevance_weight,
            )
        )

    db.commit()
    return get_concept_graph(db, course_id)


def get_ordered_prerequisite_chain(
    db: Session,
    course_id: str,
    target_co_id: str | None = None,
    suspected_slugs: list[str] | None = None,
) -> tuple[list[LrnConcept], list[LrnConcept]]:
    """Return (ordered_upstream_prerequisites, target_concepts) in topological order."""
    graph, by_id = build_networkx_graph(db, course_id)
    if not by_id:
        return [], []

    target_ids: set[str] = set()
    if target_co_id:
        co_links = db.query(LrnConceptCOMap).filter(LrnConceptCOMap.co_id == target_co_id).all()
        target_ids.update(m.concept_id for m in co_links if m.concept_id in by_id)

    if suspected_slugs:
        slug_set = {s.lower() for s in suspected_slugs}
        for cid, concept in by_id.items():
            if concept.slug.lower() in slug_set or concept.name.lower() in slug_set:
                target_ids.add(cid)

    if not target_ids:
        return [], []

    ancestors: set[str] = set()
    for tid in target_ids:
        ancestors.update(nx.ancestors(graph, tid))
    ancestors -= target_ids

    topo = list(nx.topological_sort(graph))
    ordered_prereqs = [by_id[cid] for cid in topo if cid in ancestors]
    ordered_targets = [by_id[cid] for cid in topo if cid in target_ids]
    return ordered_prereqs, ordered_targets


def isolate_root_concept_gap(
    db: Session,
    course_id: str,
    student_id: str,
    ordered_prereqs: list[LrnConcept],
    ordered_targets: list[LrnConcept],
    diagnostic_scores: dict[str, float] | None = None,
) -> LrnConcept | None:
    """Identify the earliest/deepest upstream concept below 0.60 mastery."""
    candidates = ordered_prereqs + ordered_targets
    if not candidates:
        return None

    candidate_ids = [c.id for c in candidates]
    mastery_rows = (
        db.query(LrnStudentMastery)
        .filter(
            LrnStudentMastery.student_id == student_id,
            LrnStudentMastery.concept_id.in_(candidate_ids),
        )
        .all()
    )
    mastery_map = {m.concept_id: m.mastery_score for m in mastery_rows}

    for concept in candidates:
        diag = diagnostic_scores.get(concept.id) if diagnostic_scores else None
        score = diag if diag is not None else mastery_map.get(concept.id, 0.5)
        if score < 0.60:
            return concept

    return ordered_targets[0] if ordered_targets else candidates[0]


def generate_graph_from_syllabus(
    db: Session, course_id: str, syllabus_text: str
) -> ConceptGraphResponse:
    """Use LLM (or deterministic fallback) to propose a concept DAG from syllabus text."""
    prompt = (
        "Extract engineering concepts and prerequisite edges from this syllabus text. "
        "Return JSON matching {concepts: [{name, slug, description, co_code, prerequisites: [slug]}]}.\n\n"
        f"Syllabus:\n{syllabus_text[:4000]}"
    )
    fallback = {
        "concepts": [
            {"name": "Arrays & Memory Layout", "slug": "arrays", "description": "Contiguous indexing and complexity", "co_code": "CO1", "prerequisites": []},
            {"name": "Pointers & References", "slug": "pointers", "description": "Address arithmetic and dereferencing", "co_code": "CO2", "prerequisites": ["arrays"]},
            {"name": "Singly Linked Lists", "slug": "linked-lists", "description": "Node allocation and pointer traversal", "co_code": "CO2", "prerequisites": ["pointers"]},
            {"name": "Stacks & Applications", "slug": "stacks", "description": "LIFO operations and expression evaluation", "co_code": "CO3", "prerequisites": ["arrays", "linked-lists"]},
            {"name": "Queues & Circular Buffers", "slug": "queues", "description": "FIFO scheduling and ring buffers", "co_code": "CO3", "prerequisites": ["arrays", "linked-lists"]},
        ]
    }
    generated = llm_client.generate_structured(
        prompt=prompt,
        response_schema=_GeneratedGraphPayload,
        cache_key=f"ee01_graph_{course_id}",
        fallback_payload=fallback,
    )

    slug_to_id: dict[str, str] = {}
    nodes: list[ConceptNodeDTO] = []
    co_links: list[ConceptCOLinkDTO] = []
    for item in generated.concepts:
        cid = f"c-{course_id}-{item.slug}"
        slug_to_id[item.slug] = cid
        nodes.append(
            ConceptNodeDTO(
                id=cid,
                course_id=course_id,
                name=item.name,
                slug=item.slug,
                description=item.description,
                co_codes=[item.co_code],
            )
        )
        co_links.append(
            ConceptCOLinkDTO(
                concept_id=cid,
                co_id=f"co-{course_id}-{item.co_code.lower()}",
                co_code=item.co_code,
            )
        )

    edges: list[ConceptEdgeDTO] = []
    for item in generated.concepts:
        dep_id = slug_to_id[item.slug]
        for prereq_slug in item.prerequisites:
            if prereq_slug in slug_to_id:
                edges.append(
                    ConceptEdgeDTO(
                        id=str(uuid4()),
                        prerequisite_concept_id=slug_to_id[prereq_slug],
                        dependent_concept_id=dep_id,
                        strength=2,
                    )
                )

    return save_concept_graph(db, course_id, ConceptGraphUpdateRequest(nodes=nodes, edges=edges, co_links=co_links))
