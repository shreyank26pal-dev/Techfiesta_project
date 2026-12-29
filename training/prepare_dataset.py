"""
Section 7 Dataset Builder:
Combines `training/data/pict_tagged_questions.json` (106 real PICT ESE questions) +
`training/data/team_extra_questions.csv` (Module-1 / CO1 / Lab questions),
deduplicates, splits ~85% train / ~15% holdout BY PAPER (zero paper leakage),
and writes:
  - training/data/train_smoke_20.jsonl   (tonight's 20-question Colab dry-run)
  - training/data/train_full.jsonl       (full 16-bit LoRA training set)
  - training/data/val_holdout.jsonl      (~15% held-out papers for loss check)
  - training/data/unseen_10_cos.json     (10 unseen Sem-4 COs for blind test)
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "training" / "data"

BLOOMS_NAMES = {
    1: "Remember",
    2: "Understand",
    3: "Apply",
    4: "Analyze",
    5: "Evaluate",
    6: "Create",
}

UNSEEN_10_COS_SEM4 = [
    {
        "course_title": "Software Engineering",
        "co_id": "CO1",
        "statement": "Analyse the requirements to model the software requirements through Use Case and Activity diagrams and produce an SRS document.",
        "blooms_level": 4,
        "marks": 6,
        "topics": ["Agile process model", "UML Use Case and Activity diagrams", "IEEE SRS document"],
    },
    {
        "course_title": "Software Engineering",
        "co_id": "CO2",
        "statement": "Calculate project effort and cost using Function Point Analysis or COCOMO II models to estimate resource requirements.",
        "blooms_level": 3,
        "marks": 8,
        "topics": ["LOC and Function Point (FP) estimation", "COCOMO-II model", "Project scheduling"],
    },
    {
        "course_title": "Software Engineering",
        "co_id": "CO3",
        "statement": "Design modular and maintainable software systems using appropriate design processes, patterns, and core design concepts.",
        "blooms_level": 6,
        "marks": 8,
        "topics": ["Creational, Structural and Behavioral design patterns", "Modularity, cohesion and coupling", "Refactoring"],
    },
    {
        "course_title": "Database Management System",
        "co_id": "CO1",
        "statement": "Design an Entity-Relationship (E-R) Model and transform it into a relational schema to ensure data integrity and minimize redundancy.",
        "blooms_level": 6,
        "marks": 10,
        "topics": ["ER and Extended ER diagram", "Functional Dependencies", "Normalization: 1NF, 2NF, 3NF, BCNF"],
    },
    {
        "course_title": "Database Management System",
        "co_id": "CO2",
        "statement": "Write SQL queries utilizing joins, subqueries, and aggregate functions and PL/SQL stored procedures, functions, and triggers.",
        "blooms_level": 3,
        "marks": 8,
        "topics": ["SQL joins, nested subqueries, views", "PL/SQL stored procedures, cursors and triggers"],
    },
    {
        "course_title": "Database Management System",
        "co_id": "CO3",
        "statement": "Illustrate NoSQL architectural concepts by designing a schema-less document and writing queries for CRUD operations in MongoDB.",
        "blooms_level": 3,
        "marks": 6,
        "topics": ["CAP theorem and BASE properties", "MongoDB CRUD, indexing and aggregation pipelines"],
    },
    {
        "course_title": "Database Management System",
        "co_id": "CO4",
        "statement": "Describe transaction management by explaining how ACID properties are maintained under concurrency and system failures.",
        "blooms_level": 2,
        "marks": 5,
        "topics": ["ACID properties", "Conflict and View serializability", "Two-Phase Locking and Timestamp protocols"],
    },
    {
        "course_title": "Operating Systems",
        "co_id": "CO1",
        "statement": "Differentiate various process scheduling and memory allocation algorithms under varying scenarios based on waiting time, turnaround time, and page faults.",
        "blooms_level": 4,
        "marks": 10,
        "topics": ["CPU scheduling: FCFS, SJF, Priority, Round-Robin", "Deadlock", "Paging, FIFO, LRU, Optimal page replacement"],
    },
    {
        "course_title": "Operating Systems",
        "co_id": "CO2",
        "statement": "Compare disk scheduling algorithms and file allocation methods, justifying selection to minimize seek time and fragmentation.",
        "blooms_level": 4,
        "marks": 6,
        "topics": ["UNIX/Linux Virtual File System", "Disk scheduling: FIFO, SSTF, SCAN, C-SCAN"],
    },
    {
        "course_title": "Operating Systems",
        "co_id": "CO3",
        "statement": "Design applications using appropriate process and file system calls to solve real-world scenarios and evaluate resource utilisation.",
        "blooms_level": 6,
        "marks": 8,
        "topics": ["User vs kernel mode and context switching", "Process system calls: fork, exec, wait, signal", "File system calls: open, read, write"],
    },
]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def format_training_message(record: dict) -> dict:
    """Exact chat JSONL format specified in Section 6 (Prompt 1) & Section 7."""
    user_msg = (
        f"Course: {record['course_title']}\n"
        f"CO: {record['co_id']} - {record['co_statement']}\n"
        f"Bloom's level: {BLOOMS_NAMES[int(record['blooms_level'])]}\n"
        f"Marks: {int(record['marks'])}\n"
        f"Syllabus topics: {record['topics_str']}\n"
        f"Write one exam question."
    )
    return {
        "messages": [
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": record["text"].strip()},
        ]
    }


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    master_csv_path = DATA_DIR / "pict_master_dataset.csv"
    ese_path = DATA_DIR / "pict_tagged_questions.json"
    extra_csv_path = DATA_DIR / "team_extra_questions.csv"

    records: list[dict] = []
    seen_texts: set[str] = set()

    if ese_path.exists():
        raw = json.loads(ese_path.read_text(encoding="utf-8"))
        courses = raw["courses"]
        for q in raw["questions"]:
            key = _norm(q["text"])
            if key in seen_texts:
                continue
            seen_texts.add(key)
            c_info = courses[q["course_code"]]
            co_info = c_info["outcomes"][q["co_id"]]
            records.append(
                {
                    "id": q["id"],
                    "source_type": "actual_pict_ese_pdf",
                    "course_code": q["course_code"],
                    "course_title": c_info["course_title"],
                    "paper_id": q["paper_id"],
                    "co_id": q["co_id"],
                    "co_statement": co_info["statement"],
                    "blooms_level": int(q["blooms_level"]),
                    "marks": int(q["marks"]),
                    "topics_str": ", ".join(co_info["topics"]),
                    "text": q["text"],
                }
            )

    for csv_path, default_src in [
        (extra_csv_path, "syllabus_derived"),
        (master_csv_path, "team_added"),
    ]:
        if csv_path.exists():
            with csv_path.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    key = _norm(row["text"])
                    if not key or key in seen_texts:
                        continue
                    seen_texts.add(key)
                    records.append(
                        {
                            "id": row["id"],
                            "source_type": row.get("source_type") or default_src,
                            "course_code": row["course_code"],
                            "course_title": row["course_title"],
                            "paper_id": row["paper_id"],
                            "co_id": row["co_id"],
                            "co_statement": row["co_statement"],
                            "blooms_level": int(row["blooms_level"]),
                            "marks": int(row["marks"]),
                            "topics_str": row.get("topics") or row.get("topics_str", ""),
                            "text": row["text"],
                        }
                    )

    master_fields = [
        "id",
        "source_type",
        "course_code",
        "course_title",
        "paper_id",
        "co_id",
        "co_statement",
        "blooms_level",
        "marks",
        "topics",
        "text",
    ]
    with master_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=master_fields)
        writer.writeheader()
        for r in records:
            writer.writerow(
                {
                    "id": r["id"],
                    "source_type": r["source_type"],
                    "course_code": r["course_code"],
                    "course_title": r["course_title"],
                    "paper_id": r["paper_id"],
                    "co_id": r["co_id"],
                    "co_statement": r["co_statement"],
                    "blooms_level": r["blooms_level"],
                    "marks": r["marks"],
                    "topics": r["topics_str"],
                    "text": r["text"],
                }
            )

    # Split ~15% holdout strictly BY COURSE/PAPER so similar questions never land on both sides (Section 7 Step 3)
    holdout_papers = {"2521-0305121", "PICT-MOD1-FFE", "PICT-MOD1-EEFM", "PICT-MOD3-EEFM", "2522-0305111"}
    # Keep 2522-0305111 (18 Qs) + FFE/EEFM? Let's hold out FFE (15 Qs) + EEFM (2 Qs) + PICT-LAB-COAL (2 Qs) + PICT-LAB-DSL (3 Qs) = 22 Qs (~14.5%)
    holdout_papers = {"2521-0305121", "PICT-MOD1-FFE", "PICT-MOD1-EEFM", "PICT-MOD3-EEFM", "PICT-LAB-COAL", "PICT-LAB-DSL"}

    train_records = [r for r in records if r["paper_id"] not in holdout_papers]
    val_records = [r for r in records if r["paper_id"] in holdout_papers]

    def write_jsonl(path: Path, items: list[dict]) -> None:
        lines = [
            json.dumps(format_training_message(item), ensure_ascii=False)
            for item in items
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    write_jsonl(DATA_DIR / "train_smoke_20.jsonl", train_records[:20])
    write_jsonl(DATA_DIR / "train_full.jsonl", train_records)
    write_jsonl(DATA_DIR / "val_holdout.jsonl", val_records)
    (DATA_DIR / "unseen_10_cos.json").write_text(
        json.dumps(UNSEEN_10_COS_SEM4, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "total_deduplicated_questions": len(records),
                "train_count": len(train_records),
                "val_holdout_count": len(val_records),
                "holdout_ratio": round(len(val_records) / max(1, len(records)), 3),
                "smoke_20_path": str(DATA_DIR / "train_smoke_20.jsonl"),
                "train_full_path": str(DATA_DIR / "train_full.jsonl"),
                "unseen_10_cos_path": str(DATA_DIR / "unseen_10_cos.json"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
