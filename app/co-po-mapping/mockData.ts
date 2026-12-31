import {
  cellKey,
  type CellSource,
  type CellValue,
  type CourseMatrixRecord,
  type CourseOutcomeItem,
  type CurrentActor,
  type MappingCell,
  type ProgramOutcomeItem,
} from "./types";

export const MOCK_ACTORS: Record<"COORDINATOR" | "HOD", CurrentActor> = {
  COORDINATOR: {
    id: "fac-101",
    name: "Dr. Ananya Kulkarni",
    role: "FACULTY",
    is_coordinator: true,
  },
  HOD: {
    id: "hod-201",
    name: "Prof. Rajesh Deshmukh",
    role: "HOD",
    is_coordinator: false,
  },
};

export const NBA_POS_AND_PSOS: ProgramOutcomeItem[] = [
  {
    po_id: "PO1",
    short_name: "Engineering knowledge",
    definition:
      "Apply the knowledge of mathematics, science, engineering fundamentals, and an engineering specialization to the solution of complex engineering problems.",
    kind: "PO",
  },
  {
    po_id: "PO2",
    short_name: "Problem analysis",
    definition:
      "Identify, formulate, review research literature, and analyze complex engineering problems reaching substantiated conclusions using first principles.",
    kind: "PO",
  },
  {
    po_id: "PO3",
    short_name: "Design & development",
    definition:
      "Design solutions for complex engineering problems and design system components or processes that meet specified needs with appropriate consideration.",
    kind: "PO",
  },
  {
    po_id: "PO4",
    short_name: "Investigations",
    definition:
      "Use research-based knowledge and research methods including design of experiments, analysis and interpretation of data to provide valid conclusions.",
    kind: "PO",
  },
  {
    po_id: "PO5",
    short_name: "Modern tool usage",
    definition:
      "Create, select, and apply appropriate techniques, resources, and modern engineering and IT tools including prediction and modeling.",
    kind: "PO",
  },
  {
    po_id: "PO6",
    short_name: "Engineer & society",
    definition:
      "Apply reasoning informed by the contextual knowledge to assess societal, health, safety, legal and cultural issues.",
    kind: "PO",
  },
  {
    po_id: "PO7",
    short_name: "Environment & sustainability",
    definition:
      "Understand the impact of the professional engineering solutions in societal and environmental contexts, and demonstrate knowledge of sustainable development.",
    kind: "PO",
  },
  {
    po_id: "PO8",
    short_name: "Ethics",
    definition:
      "Apply ethical principles and commit to professional ethics and responsibilities and norms of the engineering practice.",
    kind: "PO",
  },
  {
    po_id: "PO9",
    short_name: "Individual & team work",
    definition:
      "Function effectively as an individual, and as a member or leader in diverse teams, and in multidisciplinary settings.",
    kind: "PO",
  },
  {
    po_id: "PO10",
    short_name: "Communication",
    definition:
      "Communicate effectively on complex engineering activities with the engineering community and with society at large.",
    kind: "PO",
  },
  {
    po_id: "PO11",
    short_name: "Project management",
    definition:
      "Demonstrate knowledge and understanding of the engineering and management principles and apply these to one's own work.",
    kind: "PO",
  },
  {
    po_id: "PO12",
    short_name: "Lifelong learning",
    definition:
      "Recognize the need for, and have the preparation and ability to engage in independent and life-long learning in technological change.",
    kind: "PO",
  },
  {
    po_id: "PSO1",
    short_name: "Algorithmic systems",
    definition:
      "Design, analyze, and implement efficient algorithms and data structures for scalable software systems.",
    kind: "PSO",
  },
  {
    po_id: "PSO2",
    short_name: "Full-stack engineering",
    definition:
      "Apply modern software engineering practices, databases, and cloud tooling to build reliable applications.",
    kind: "PSO",
  },
  {
    po_id: "PSO3",
    short_name: "Applied AI & analytics",
    definition:
      "Leverage data-driven modeling and computational intelligence to solve domain-specific problems.",
    kind: "PSO",
  },
];

function buildCells(
  cos: CourseOutcomeItem[],
  pos: ProgramOutcomeItem[],
  presets: Record<
    string,
    {
      value: CellValue;
      ai_value: Exclude<CellValue, null>;
      source: CellSource;
      rationale: string;
      notes?: string;
    }
  >
): Record<string, MappingCell> {
  const cells: Record<string, MappingCell> = {};
  for (const co of cos) {
    for (const po of pos) {
      const key = cellKey(co.co_id, po.po_id);
      const preset = presets[key];
      const defaultAi: Exclude<CellValue, null> =
        po.po_id === "PO1" || po.po_id === "PO2"
          ? "2"
          : po.po_id === "PO7" || po.po_id === "PO8"
            ? "NA"
            : "1";
      cells[key] = {
        co_id: co.co_id,
        co_text: co.co_text,
        bloom_level: co.bloom_level,
        po_id: po.po_id,
        value: preset ? preset.value : defaultAi,
        source: preset ? preset.source : "ai",
        ai_value: preset ? preset.ai_value : defaultAi,
        rationale: preset
          ? preset.rationale
          : `System matched ${defaultAi === "NA" ? "no direct alignment" : `level ${defaultAi} support`} between "${co.co_text}" (${co.bloom_level}) and ${po.po_id} (${po.short_name}).`,
        notes: preset?.notes ?? "",
        validation_flags: [],
      };
    }
  }
  return cells;
}

const CS301_COS: CourseOutcomeItem[] = [
  {
    co_id: "CO1",
    co_text:
      "Analyze time and space complexity of iterative and recursive algorithms using asymptotic notations.",
    bloom_level: "Analyze",
  },
  {
    co_id: "CO2",
    co_text:
      "Implement linear data structures including arrays, linked lists, stacks, and queues for memory-efficient storage.",
    bloom_level: "Apply",
  },
  {
    co_id: "CO3",
    co_text:
      "Design tree and graph traversal strategies to solve hierarchical and network routing problems.",
    bloom_level: "Create",
  },
  {
    co_id: "CO4",
    co_text:
      "Evaluate hashing, sorting, and searching techniques against dataset scale and collision trade-offs.",
    bloom_level: "Evaluate",
  },
  {
    co_id: "CO5",
    co_text:
      "Apply standard data-structure libraries and debugging tools in team-based programming labs.",
    bloom_level: "Apply",
  },
  {
    co_id: "CO6",
    co_text:
      "Select and justify algorithmic paradigms such as greedy, divide-and-conquer, and dynamic programming for optimization problems.",
    bloom_level: "Evaluate",
  },
];

const CS301_PRESETS: Record<
  string,
  {
    value: CellValue;
    ai_value: Exclude<CellValue, null>;
    source: CellSource;
    rationale: string;
    notes?: string;
  }
> = {
  "CO1::PO1": {
    value: "3",
    ai_value: "3",
    source: "manual",
    rationale:
      "Asymptotic analysis directly relies on mathematical recurrences and discrete foundations.",
  },
  "CO1::PO2": {
    value: "3",
    ai_value: "3",
    source: "ai",
    rationale:
      "Complexity proofs require formulating and analyzing algorithmic bounds from first principles.",
  },
  "CO1::PO3": {
    value: "1",
    ai_value: "3",
    source: "edited",
    rationale:
      "Baseline rubric scored 3 assuming design trade-offs are covered alongside complexity proofs.",
    notes: "", // Intentional unexplained major disagreement (3 -> 1) for validation demo
  },
  "CO2::PO1": {
    value: "3",
    ai_value: "3",
    source: "manual",
    rationale: "Core engineering fundamentals of memory layout and pointers.",
  },
  "CO2::PO3": {
    value: "2",
    ai_value: "2",
    source: "ai",
    rationale: "Implementing ADTs exercises component-level design.",
  },
  "CO2::PSO1": {
    value: "3",
    ai_value: "3",
    source: "manual",
    rationale: "Directly builds algorithmic data-structure implementation skill.",
  },
  "CO3::PO2": {
    value: "3",
    ai_value: "3",
    source: "ai",
    rationale: "Graph routing requires problem decomposition and modeling.",
  },
  "CO3::PO3": {
    value: "3",
    ai_value: "2",
    source: "edited",
    rationale: "Baseline rubric suggested partial design alignment.",
    notes:
      "CO3 explicitly requires designing custom tree/graph structures in Lab 5.",
  },
  "CO3::PSO1": {
    value: "3",
    ai_value: "3",
    source: "ai",
    rationale: "Strong alignment with scalable algorithmic systems.",
  },
  "CO4::PO4": {
    value: "2",
    ai_value: "2",
    source: "ai",
    rationale: "Empirical benchmarking of sorting and hashing collisions.",
  },
  "CO5::PO5": {
    value: "3",
    ai_value: "3",
    source: "manual",
    rationale: "Uses profilers, debuggers, and standard template libraries.",
  },
  "CO5::PO9": {
    value: "2",
    ai_value: "2",
    source: "ai",
    rationale: "Pair programming labs develop team collaboration.",
  },
};

// Make PO7 & PO11 completely unmapped (NA) in CS301 so PO_NO_CO validation flags fire cleanly
for (const co of CS301_COS) {
  CS301_PRESETS[cellKey(co.co_id, "PO7")] = {
    value: "NA",
    ai_value: "NA",
    source: "ai",
    rationale: "Data structures syllabus has no environmental sustainability unit.",
  };
  CS301_PRESETS[cellKey(co.co_id, "PO11")] = {
    value: "NA",
    ai_value: "NA",
    source: "ai",
    rationale: "No formal project management or budgeting assessment in CS301.",
  };
}

const CS302_COS: CourseOutcomeItem[] = [
  {
    co_id: "CO1",
    co_text:
      "Explain operating system kernel architecture, system calls, and process lifecycle states.",
    bloom_level: "Understand",
  },
  {
    co_id: "CO2",
    co_text:
      "Analyze CPU scheduling algorithms and synchronization primitives to prevent race conditions.",
    bloom_level: "Analyze",
  },
  {
    co_id: "CO3",
    co_text:
      "Design deadlock avoidance and virtual memory page-replacement mechanisms.",
    bloom_level: "Create",
  },
  {
    co_id: "CO4",
    co_text:
      "Implement concurrent POSIX threads and IPC pipelines using Linux system tools.",
    bloom_level: "Apply",
  },
];

const CS303_COS: CourseOutcomeItem[] = [
  {
    co_id: "CO1",
    co_text:
      "Model relational schemas using ER diagrams and integrity constraints.",
    bloom_level: "Apply",
  },
  {
    co_id: "CO2",
    co_text:
      "Normalize database relations up to BCNF to eliminate update anomalies.",
    bloom_level: "Analyze",
  },
  {
    co_id: "CO3",
    co_text:
      "Construct optimized SQL queries, indexing strategies, and transaction schedules.",
    bloom_level: "Create",
  },
  {
    co_id: "CO4",
    co_text:
      "Evaluate ACID compliance, concurrency control, and crash recovery protocols.",
    bloom_level: "Evaluate",
  },
];

function buildCleanCells(
  cos: CourseOutcomeItem[],
  pos: ProgramOutcomeItem[]
): Record<string, MappingCell> {
  const cells: Record<string, MappingCell> = {};
  cos.forEach((co, rIdx) => {
    pos.forEach((po, cIdx) => {
      const val: Exclude<CellValue, null> =
        (rIdx + cIdx) % 5 === 0
          ? "3"
          : (rIdx + cIdx) % 3 === 0
            ? "2"
            : (rIdx + cIdx) % 4 === 0
              ? "NA"
              : "1";
      cells[cellKey(co.co_id, po.po_id)] = {
        co_id: co.co_id,
        co_text: co.co_text,
        bloom_level: co.bloom_level,
        po_id: po.po_id,
        value: val,
        source: cIdx % 2 === 0 ? "manual" : "ai",
        ai_value: val,
        rationale: `Aligned ${co.co_id} (${co.bloom_level}) to ${po.po_id} (${po.short_name}) based on syllabus rubric.`,
        notes: "",
        validation_flags: [],
      };
    });
  });
  return cells;
}

export const INITIAL_COURSES: CourseMatrixRecord[] = [
  {
    course_id: "cs301-2026",
    course_code: "CS301",
    course_title: "Data Structures & Algorithms",
    academic_year: "2026-27",
    version: "v1.2",
    department: "Computer Engineering",
    coordinator_name: "Dr. Ananya Kulkarni",
    status: "Draft",
    cos: CS301_COS,
    pos: NBA_POS_AND_PSOS,
    cells: buildCells(CS301_COS, NBA_POS_AND_PSOS, CS301_PRESETS),
  },
  {
    course_id: "cs302-2026",
    course_code: "CS302",
    course_title: "Operating Systems",
    academic_year: "2026-27",
    version: "v1.0",
    department: "Computer Engineering",
    coordinator_name: "Dr. Ananya Kulkarni",
    status: "Submitted",
    cos: CS302_COS,
    pos: NBA_POS_AND_PSOS,
    cells: buildCleanCells(CS302_COS, NBA_POS_AND_PSOS),
  },
  {
    course_id: "cs303-2026",
    course_code: "CS303",
    course_title: "Database Management Systems",
    academic_year: "2026-27",
    version: "v2.0",
    department: "Computer Engineering",
    coordinator_name: "Dr. Ananya Kulkarni",
    status: "Locked",
    approved_at: "2026-11-14",
    cos: CS303_COS,
    pos: NBA_POS_AND_PSOS,
    cells: buildCleanCells(CS303_COS, NBA_POS_AND_PSOS),
  },
  {
    course_id: "cs301-2025",
    course_code: "CS301",
    course_title: "Data Structures & Algorithms",
    academic_year: "2025-26",
    version: "v1.0",
    department: "Computer Engineering",
    coordinator_name: "Dr. Ananya Kulkarni",
    status: "Approved",
    approved_at: "2025-10-08",
    cos: CS301_COS,
    pos: NBA_POS_AND_PSOS,
    cells: buildCleanCells(CS301_COS, NBA_POS_AND_PSOS),
  },
];
