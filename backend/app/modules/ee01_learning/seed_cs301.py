"""Idempotent Golden Dataset seed for CS301 Data Structures & EE01 Concept DAG."""

from uuid import uuid4
from sqlalchemy.orm import Session

from app.core.models import (
    CoreCourse,
    CoreCourseInstructor,
    CoreDepartment,
    CoreEnrollment,
    CoreInstitution,
    CoreProgram,
    CoreUser,
)
from app.modules.ee01_learning.adaptive_engine import generate_learning_path
from app.modules.ee01_learning.models import (
    LrnConcept,
    LrnConceptCOMap,
    LrnConceptEdge,
    LrnStudentMastery,
)
from app.shared.contracts import DataProvenance

COURSE_ID = "course-cs301"

CS301_CONCEPTS = [
    ("c-vars", "Variables & Loops", "variables-loops", "Memory variables, iteration, and tracing control flow", 1, "CO1", []),
    ("c-arrays", "Arrays & Indexing", "arrays", "Contiguous memory allocation and O(1) offset addressing", 1, "CO1", ["c-vars"]),
    ("c-pointers", "Pointers & References", "pointers", "Memory addresses, dereferencing, and pointer assignment", 2, "CO2", ["c-arrays"]),
    ("c-dynmem", "Dynamic Memory (malloc/free)", "dynamic-memory", "Heap allocation, lifetime management, and NULL safety", 2, "CO2", ["c-pointers"]),
    ("c-sll", "Singly Linked Lists", "linked-lists", "Node structures, head/tail insertion, and pointer traversal", 2, "CO2", ["c-pointers", "c-dynmem"]),
    ("c-dll", "Doubly Linked Lists", "doubly-linked-lists", "Bidirectional prev/next links and O(1) deletion", 2, "CO2", ["c-sll"]),
    ("c-stacks", "Stacks & LIFO Applications", "stacks", "Push/pop invariants, expression evaluation, and call stacks", 2, "CO3", ["c-arrays", "c-sll"]),
    ("c-queues", "Queues & Circular Buffers", "queues", "FIFO scheduling, circular modulo indexing, and deque", 2, "CO3", ["c-arrays", "c-sll"]),
    ("c-recursion", "Recursion & Call Frames", "recursion", "Base cases, recursive decomposition, and stack frames", 2, "CO4", ["c-stacks"]),
    ("c-trees", "Binary Trees", "binary-trees", "Hierarchical nodes, height, and structural recursion", 3, "CO4", ["c-sll", "c-recursion"]),
    ("c-bst", "Binary Search Trees", "bst", "Ordering invariants, O(log N) search, insert, and delete", 3, "CO4", ["c-trees"]),
    ("c-traversals", "Tree & Graph Traversals (BFS/DFS)", "traversals", "Level-order (Queue) and depth-first (Stack/Recursion) visits", 3, "CO5", ["c-queues", "c-trees"]),
    ("c-graphs", "Graphs & Adjacency Lists", "graphs", "Vertices, edges, adjacency representation, and shortest paths", 3, "CO5", ["c-sll", "c-traversals"]),
    ("c-hashing", "Hashing & Collision Handling", "hashing", "Hash functions, chaining via linked lists, and probing", 2, "CO5", ["c-arrays", "c-sll"]),
]


def seed_golden_ee01(db: Session) -> None:
    """Populate demo users, CS301 course, 14-node DAG, and Aarav's baseline EE01 scenario."""
    if db.query(CoreCourse).filter(CoreCourse.id == COURSE_ID).first():
        return

    inst = CoreInstitution(id="inst-pict", name="Pune Institute of Computer Technology", code="PICT", accreditation_body="NBA")
    dept = CoreDepartment(id="dept-cse", institution_id=inst.id, name="Computer Engineering", code="CE")
    prog = CoreProgram(id="prog-btech-ce", department_id=dept.id, name="B.Tech Computer Engineering", degree_type="B.Tech")
    db.add_all([inst, dept, prog])

    users = [
        CoreUser(id="user-admin", email="admin@acadiq.edu", full_name="System Admin", role="ADMIN", department_id=dept.id),
        CoreUser(id="user-coord", email="kulkarni@acadiq.edu", full_name="Dr. S. Kulkarni (Coordinator)", role="FACULTY", department_id=dept.id),
        CoreUser(id="user-faculty", email="deshmukh@acadiq.edu", full_name="Prof. R. Deshmukh", role="FACULTY", department_id=dept.id),
        CoreUser(id="user-hod", email="hod.ce@acadiq.edu", full_name="Dr. A. Patil (HoD)", role="HOD", department_id=dept.id),
        CoreUser(id="user-iqac", email="iqac@acadiq.edu", full_name="Dr. M. Joshi (IQAC)", role="IQAC", department_id=dept.id),
        CoreUser(id="stu-aarav", email="aarav@acadiq.edu", full_name="Aarav Sharma", role="STUDENT", department_id=dept.id, roll_number="CE3014"),
        CoreUser(id="stu-priya", email="priya@acadiq.edu", full_name="Priya Nair", role="STUDENT", department_id=dept.id, roll_number="CE3022"),
    ]
    db.add_all(users)

    course = CoreCourse(
        id=COURSE_ID,
        program_id=prog.id,
        code="CS301",
        title="Data Structures & Algorithms",
        semester=3,
        academic_year="2026-27",
        coordinator_id="user-coord",
        prerequisite_course_ids=["CS201"],
    )
    db.add(course)
    db.add_all([
        CoreCourseInstructor(id="ci-1", course_id=COURSE_ID, faculty_id="user-coord", section_name="A", is_coordinator=True),
        CoreCourseInstructor(id="ci-2", course_id=COURSE_ID, faculty_id="user-faculty", section_name="B", is_coordinator=False),
        CoreEnrollment(id="enr-1", course_id=COURSE_ID, student_id="stu-aarav", status="ACTIVE"),
        CoreEnrollment(id="enr-2", course_id=COURSE_ID, student_id="stu-priya", status="ACTIVE"),
    ])

    for cid, name, slug, desc, diff, co_code, prereqs in CS301_CONCEPTS:
        resources = [
            {
                "title": f"{name} — Core Visual Guide",
                "resource_type": "NOTE",
                "url_or_ref": f"#guide-{slug}",
                "summary": f"Step-by-step memory model and invariants for {name}.",
                "source": "CURRICULUM",
            }
        ]
        db.add(
            LrnConcept(
                id=cid,
                course_id=COURSE_ID,
                name=name,
                slug=slug,
                description=desc,
                difficulty_base=diff,
                learning_resources=resources,
            )
        )
        db.add(
            LrnConceptCOMap(
                id=f"map-{cid}",
                concept_id=cid,
                co_id=f"co-cs301-{co_code.lower()}",
                co_code=co_code,
                relevance_weight=1.0,
            )
        )
        for prereq_id in prereqs:
            db.add(
                LrnConceptEdge(
                    id=f"edge-{prereq_id}-{cid}",
                    course_id=COURSE_ID,
                    prerequisite_concept_id=prereq_id,
                    dependent_concept_id=cid,
                    strength=2,
                )
            )

    db.flush()

    # Aarav Sharma: strong on Arrays (0.78), weak root gap on Pointers (0.28) & Linked Lists (0.36) -> failing Stacks (0.32)
    aarav_mastery = {
        "c-vars": (0.85, DataProvenance.OBSERVED.value, False),
        "c-arrays": (0.78, DataProvenance.OBSERVED.value, False),
        "c-pointers": (0.28, DataProvenance.OBSERVED.value, True),
        "c-dynmem": (0.34, DataProvenance.PREDICTED.value, False),
        "c-sll": (0.36, DataProvenance.OBSERVED.value, False),
        "c-dll": (0.40, DataProvenance.PREDICTED.value, False),
        "c-stacks": (0.32, DataProvenance.OBSERVED.value, False),
        "c-queues": (0.42, DataProvenance.OBSERVED.value, False),
    }
    for cid, (score, prov, persistent) in aarav_mastery.items():
        db.add(
            LrnStudentMastery(
                id=str(uuid4()),
                student_id="stu-aarav",
                concept_id=cid,
                mastery_score=score,
                provenance=prov,
                attempts_count=3 if persistent else 1,
                consecutive_failures=2 if persistent else 0,
                persistent_difficulty=persistent,
            )
        )

    # Priya Nair: strong overall
    for cid in ["c-vars", "c-arrays", "c-pointers", "c-sll", "c-stacks", "c-queues"]:
        db.add(
            LrnStudentMastery(
                id=str(uuid4()),
                student_id="stu-priya",
                concept_id=cid,
                mastery_score=0.84,
                provenance=DataProvenance.OBSERVED.value,
                attempts_count=1,
            )
        )

    db.commit()

    # Provision Aarav's EE07-triggered remedial path for CO3
    generate_learning_path(
        db=db,
        student_id="stu-aarav",
        course_id=COURSE_ID,
        target_co_id="co-cs301-co3",
        target_co_code="CO3",
        intervention_id="int-demo-aarav-co3",
        suspected_weak_concepts=["stacks", "linked-lists"],
        baseline_score_pct=32.5,
        evidence_summary=[
            "CIA1 CO2 (Linked Lists) scored 36%",
            "CIA2 CO3 (Stacks & Queues) dropped to 32.5%",
        ],
    )
