"""Idempotent seed for NBA POs/PSOs (15 items), OBE config, and guru-ui courses."""

from sqlalchemy.orm import Session

from app.core.models import CoreCourse, CoreProgramOutcome, CoreUser
from app.modules.ee04_obe.models import ObeAttainmentConfig, ObeCoPoMapping, ObeCourseOutcome

# Exact 15 POs & PSOs aligned with frontend app/co-po-mapping/mockData.ts
NBA_POS = [
    ("PO1", "PO", "Engineering knowledge", "Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to the solution of complex engineering problems."),
    ("PO2", "PO", "Problem analysis", "Identify, formulate, review research literature, and analyze complex engineering problems reaching substantiated conclusions using first principles."),
    ("PO3", "PO", "Design & development", "Design solutions for complex engineering problems and design system components or processes that meet specified needs with appropriate consideration."),
    ("PO4", "PO", "Investigations", "Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data to provide valid conclusions."),
    ("PO5", "PO", "Modern tool usage", "Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling."),
    ("PO6", "PO", "Engineer & society", "Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues."),
    ("PO7", "PO", "Environment & sustainability", "Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate knowledge of sustainable development."),
    ("PO8", "PO", "Ethics", "Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice."),
    ("PO9", "PO", "Individual & team work", "Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings."),
    ("PO10", "PO", "Communication", "Communicate effectively on complex engineering activities with the engineering community and with society at large."),
    ("PO11", "PO", "Project management", "Demonstrate knowledge and understanding of the engineering and management principles and apply these to one's own work."),
    ("PO12", "PO", "Lifelong learning", "Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in technological change."),
    ("PSO1", "PSO", "Algorithmic systems", "Design, analyze, and implement efficient algorithms and data structures for scalable software systems."),
    ("PSO2", "PSO", "Full-stack engineering", "Apply modern software engineering practices, databases, and cloud tooling to build reliable applications."),
    ("PSO3", "PSO", "Applied AI & analytics", "Leverage data-driven modeling and computational intelligence to solve domain-specific problems."),
]

CS301_COS = [
    ("CO1", "Analyze asymptotic time and space complexity of iterative and recursive algorithms using Big-O notation.", "Analyze", 78.0),
    ("CO2", "Implement linear data structures including linked lists, stacks, and queues using dynamic memory allocation.", "Apply", 61.5),
    ("CO3", "Construct binary search trees, AVL balanced trees, and priority heaps to optimize search and retrieval operations.", "Create", 48.0),
    ("CO4", "Apply graph traversal algorithms (BFS, DFS) and shortest-path strategies to solve network routing problems.", "Apply", 66.0),
    ("CO5", "Evaluate sorting and hashing techniques with collision resolution for large-scale data indexing.", "Evaluate", 59.0),
    ("CO6", "Select and justify algorithmic paradigms such as greedy, divide-and-conquer, and dynamic programming for optimization problems.", "Evaluate", 63.0),
]

CS302_COS = [
    ("CO1", "Explain operating system kernel architecture, system calls, and process lifecycle states.", "Understand", 72.0),
    ("CO2", "Analyze CPU scheduling algorithms and synchronization primitives to prevent race conditions.", "Analyze", 64.0),
    ("CO3", "Design deadlock avoidance and virtual memory page-replacement mechanisms.", "Create", 58.0),
    ("CO4", "Implement concurrent POSIX threads and IPC pipelines using Linux system tools.", "Apply", 70.0),
]

CS303_COS = [
    ("CO1", "Model relational schemas using ER diagrams and integrity constraints.", "Apply", 79.0),
    ("CO2", "Normalize database relations up to BCNF to eliminate update anomalies.", "Analyze", 74.0),
    ("CO3", "Construct optimized SQL queries, indexing strategies, and transaction schedules.", "Create", 68.0),
    ("CO4", "Evaluate ACID compliance, concurrency control, and crash recovery protocols.", "Evaluate", 65.0),
]

GURU_COURSES = [
    ("cs301-2026", "CS301", "Data Structures & Algorithms", "2026-27", "v1.2", "Draft", None, CS301_COS),
    ("cs302-2026", "CS302", "Operating Systems", "2026-27", "v1.0", "Submitted", None, CS302_COS),
    ("cs303-2026", "CS303", "Database Management Systems", "2026-27", "v2.0", "Locked", "2026-11-14", CS303_COS),
    ("cs301-2025", "CS301", "Data Structures & Algorithms", "2025-26", "v1.0", "Approved", "2025-10-08", CS301_COS),
]

CS301_PRESETS: dict[tuple[str, str], tuple[int, int, str, str, str]] = {
    ("CO1", "PO1"): (3, 3, "manual", "Asymptotic complexity builds directly on discrete math and calculus bounds.", ""),
    ("CO1", "PO2"): (3, 3, "manual", "Core problem analysis skill: decomposing algorithm bottlenecks.", ""),
    ("CO1", "PO3"): (1, 3, "edited", "Baseline rubric scored 3 assuming design trade-offs are covered alongside complexity proofs.", ""),
    ("CO1", "PSO1"): (3, 3, "ai", "Directly aligns with designing efficient algorithmic software systems.", ""),
    ("CO2", "PO1"): (2, 2, "manual", "Applies foundational pointer and memory layout principles.", ""),
    ("CO2", "PO3"): (3, 3, "manual", "Designing custom ADTs (stacks, queues, lists) from scratch.", ""),
    ("CO2", "PO5"): (3, 3, "ai", "Uses C/C++ memory debuggers and compiler sanitizers.", ""),
    ("CO2", "PSO1"): (3, 3, "ai", "Core building blocks for scalable systems software.", ""),
    ("CO3", "PO2"): (3, 3, "ai", "Analyzing worst-case search imbalance in binary trees.", ""),
    ("CO3", "PO3"): (3, 3, "manual", "Constructing self-balancing AVL rotations and heap structures.", ""),
    ("CO3", "PO4"): (2, 2, "ai", "Empirical benchmarking of tree height vs lookup latency.", ""),
    ("CO3", "PSO1"): (3, 3, "ai", "High-throughput indexing and tree structures.", ""),
    ("CO4", "PO2"): (3, 3, "ai", "Formulating real-world routing problems as weighted graphs.", ""),
    ("CO4", "PO3"): (2, 2, "ai", "Designing BFS/DFS/Dijkstra network solvers.", ""),
    ("CO4", "PSO3"): (2, 2, "ai", "Graph traversal underpins search and knowledge-graph analytics.", ""),
    ("CO5", "PO4"): (3, 3, "manual", "Experimental comparison of sorting and hashing collisions.", ""),
    ("CO5", "PO5"): (3, 3, "manual", "Uses profilers, debuggers, and standard template libraries.", ""),
    ("CO5", "PO9"): (2, 2, "ai", "Pair programming labs develop team collaboration.", ""),
}


def _bloom_to_code(bloom: str) -> str:
    mapping = {
        "Remember": "L1_REMEMBER",
        "Understand": "L2_UNDERSTAND",
        "Apply": "L3_APPLY",
        "Analyze": "L4_ANALYZE",
        "Evaluate": "L5_EVALUATE",
        "Create": "L6_CREATE",
    }
    return mapping.get(bloom, "L3_APPLY")


def _seed_course_outcomes_and_cells(
    db: Session,
    course_id: str,
    cos_spec: list[tuple[str, str, str, float]],
    pos: list[CoreProgramOutcome],
    use_cs301_presets: bool,
) -> None:
    if db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == course_id).count() > 0:
        return

    created_cos: list[tuple[str, str, ObeCourseOutcome]] = []
    for co_code, stmt, bloom, older in cos_spec:
        co_row = ObeCourseOutcome(
            id=f"co-{course_id}-{co_code.lower()}",
            course_id=course_id,
            co_code=co_code,
            statement=stmt,
            bloom_target_level=_bloom_to_code(bloom),
            quality_score=0.90,
            older_attainment_pct=older,
            status="APPROVED",
        )
        db.add(co_row)
        created_cos.append((co_code, bloom, co_row))
    db.flush()

    for r_idx, (co_code, bloom, co_row) in enumerate(created_cos):
        for c_idx, po in enumerate(pos):
            if use_cs301_presets:
                if po.code in {"PO7", "PO11"}:
                    val, ai_val, src, rat, notes = (0, 0, "ai", f"CS301 syllabus has no {po.title.lower()} unit.", "")
                elif (co_code, po.code) in CS301_PRESETS:
                    val, ai_val, src, rat, notes = CS301_PRESETS[(co_code, po.code)]
                else:
                    ai_val = 2 if po.code in {"PO1", "PO2"} else (0 if po.code == "PO7" else 1)
                    val, src, rat, notes = ai_val, "ai", f"Suggested baseline correlation for {co_code} ({bloom}) against {po.code} ({po.title}).", ""
            else:
                idx_sum = r_idx + c_idx
                ai_val = 3 if idx_sum % 5 == 0 else (2 if idx_sum % 3 == 0 else (0 if idx_sum % 4 == 0 else 1))
                val = ai_val
                src = "manual" if c_idx % 2 == 0 else "ai"
                rat = f"Aligned {co_code} ({bloom}) to {po.code} ({po.title}) based on syllabus rubric."
                notes = ""

            db.add(
                ObeCoPoMapping(
                    id=f"map-{course_id}-{co_code.lower()}-{po.code.lower()}",
                    co_id=co_row.id,
                    po_id=po.id,
                    correlation_level=val,
                    ai_suggested_level=ai_val,
                    source=src,
                    ai_rationale=rat,
                    manual_reason=notes,
                    validation_flags=[],
                    approval_status="APPROVED" if not use_cs301_presets else "AI_SUGGESTED",
                )
            )


def seed_golden_obe(db: Session) -> None:
    """Seed NBA PO1-PO12 + PSO1-PSO3, default config, guru-ui actors & courses."""
    if not db.query(CoreCourse).filter(CoreCourse.id == "course-cs301").first():
        return

    # Ensure guru-ui actors exist
    for uid, email, name, role in [
        ("fac-101", "ananya.kulkarni@acadiq.edu", "Dr. Ananya Kulkarni", "FACULTY"),
        ("hod-201", "rajesh.deshmukh@acadiq.edu", "Prof. Rajesh Deshmukh", "HOD"),
    ]:
        if not db.query(CoreUser).filter(CoreUser.id == uid).first():
            db.add(CoreUser(id=uid, email=email, full_name=name, role=role, department_id="dept-cse"))

    if not db.query(ObeAttainmentConfig).filter(ObeAttainmentConfig.id == "cfg-pict-default").first():
        db.add(
            ObeAttainmentConfig(
                id="cfg-pict-default",
                institution_id="inst-pict",
                direct_weight=0.80,
                indirect_weight=0.20,
                student_target_pct=60.0,
            )
        )

    # Ensure all 15 NBA PO1..PO12 + PSO1..PSO3 exist
    pos: list[CoreProgramOutcome] = []
    for code, po_type, title, desc in NBA_POS:
        po_id = f"po-ce-{code.lower()}"
        existing_po = db.query(CoreProgramOutcome).filter(CoreProgramOutcome.id == po_id).first()
        if not existing_po:
            existing_po = CoreProgramOutcome(
                id=po_id,
                program_id="prog-btech-ce",
                code=code,
                po_type=po_type,
                title=title,
                description=desc,
            )
            db.add(existing_po)
        else:
            existing_po.title = title
            existing_po.description = desc
        pos.append(existing_po)
    db.flush()

    # Keep legacy course-cs301 COs (CO1-CO5) for EE01 tests
    if db.query(ObeCourseOutcome).filter(ObeCourseOutcome.course_id == "course-cs301").count() == 0:
        for co_code, stmt, bloom, older in CS301_COS[:5]:
            db.add(
                ObeCourseOutcome(
                    id=f"co-cs301-{co_code.lower()}",
                    course_id="course-cs301",
                    co_code=co_code,
                    statement=stmt,
                    bloom_target_level=_bloom_to_code(bloom),
                    quality_score=0.90,
                    older_attainment_pct=older,
                    status="APPROVED",
                )
            )

    # Seed guru-ui courses (cs301-2026, cs302-2026, cs303-2026, cs301-2025)
    for cid, code, title, ay, ver, m_status, app_at, cos_spec in GURU_COURSES:
        c_row = db.query(CoreCourse).filter(CoreCourse.id == cid).first()
        if not c_row:
            c_row = CoreCourse(
                id=cid,
                program_id="prog-btech-ce",
                code=code,
                title=title,
                semester=3,
                academic_year=ay,
                version=ver,
                department_name="Computer Engineering",
                coordinator_name="Dr. Ananya Kulkarni",
                mapping_status=m_status,
                approved_at=app_at,
                coordinator_id="fac-101",
            )
            db.add(c_row)
            db.flush()
        _seed_course_outcomes_and_cells(db, cid, cos_spec, pos, use_cs301_presets=(cid == "cs301-2026"))

    db.commit()
