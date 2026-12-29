/**
 * Sample course, paper and questions, used until the backend and feature 1
 * are connected. The paper reproduces the worked example in
 * feature2_plan.md section 5 once the sample upload is confirmed.
 */

import type {
  CourseVersion,
  Paper,
  SuggestedQuestion,
} from "../types";

export const SAMPLE_COURSE: CourseVersion = {
  _id: "cv_cs301_2026_v1",
  course_code: "CS301",
  course_title: "Operating systems",
  status: "approved",
  outcomes: [
    {
      co_id: "CO1",
      statement: "Explain operating system structures and process management.",
      blooms_level: 2,
      topics: ["OS structure", "Processes", "Threads"],
    },
    {
      co_id: "CO2",
      statement: "Apply process scheduling algorithms to given workloads.",
      blooms_level: 3,
      topics: ["FCFS", "SJF", "Round Robin", "Priority scheduling"],
    },
    {
      co_id: "CO3",
      statement: "Analyze synchronization problems and apply classical solutions.",
      blooms_level: 4,
      topics: ["Critical sections", "Semaphores", "Monitors", "Deadlock"],
    },
    {
      co_id: "CO4",
      statement: "Apply page replacement policies to given reference strings.",
      blooms_level: 3,
      topics: ["Paging", "Segmentation", "Virtual memory", "Page replacement"],
    },
    {
      co_id: "CO5",
      statement: "Explain file systems and disk scheduling methods.",
      blooms_level: 2,
      topics: ["File allocation", "Directories", "Disk scheduling"],
    },
  ],
};

/** Section A: 5 x 2 marks, all compulsory. Section B: 4 x 10 marks, any 2. */
export function buildEmptyPaper(): Paper {
  const questions: Paper["questions"] = {};
  for (let i = 1; i <= 5; i += 1) {
    questions[`Q${i}`] = {
      text: null,
      marks: 2,
      co_id: null,
      blooms_level: null,
      tags_confirmed: false,
      source: null,
      card: null,
    };
  }
  for (let i = 6; i <= 9; i += 1) {
    questions[`Q${i}`] = {
      text: null,
      marks: 10,
      co_id: null,
      blooms_level: null,
      tags_confirmed: false,
      source: null,
      card: null,
    };
  }
  return {
    _id: "paper_001",
    course_version_id: SAMPLE_COURSE._id,
    status: "draft",
    total_marks: 30,
    cos_tested: SAMPLE_COURSE.outcomes.map((co) => ({ co_id: co.co_id, min_marks: 2 })),
    sections: [
      { name: "A", attempt: 5, children: ["Q1", "Q2", "Q3", "Q4", "Q5"] },
      { name: "B", attempt: 2, children: ["Q6", "Q7", "Q8", "Q9"] },
    ],
    questions,
    accepted_flags: [],
  };
}

/**
 * What the mock upload "reads" from the sample Word paper: 8 questions,
 * leaving Q9 empty. Once confirmed as suggested, coverage matches the
 * section 5 table (CO3 skippable via Q6+Q7, CO4 too light, CO5 missing).
 */
export const SAMPLE_UPLOAD: SuggestedQuestion[] = [
  { id: "Q1", text: "Define a process and list the states in its life cycle.", marks: 2, suggested_cos: ["CO1"], suggested_blooms: 1 },
  { id: "Q2", text: "Differentiate between a process and a thread.", marks: 2, suggested_cos: ["CO1", "CO2"], suggested_blooms: 2 },
  { id: "Q3", text: "Define turnaround time and waiting time for a process.", marks: 2, suggested_cos: ["CO2"], suggested_blooms: 1 },
  { id: "Q4", text: "What is preemptive scheduling? Give one example.", marks: 2, suggested_cos: ["CO2"], suggested_blooms: 2 },
  { id: "Q5", text: "List any two page replacement policies with one line each.", marks: 2, suggested_cos: ["CO4"], suggested_blooms: 1 },
  { id: "Q6", text: "Explain the structure of an operating system with a neat diagram, and compare monolithic and microkernel designs.", marks: 10, suggested_cos: ["CO1"], suggested_blooms: 2 },
  { id: "Q7", text: "For the given process table, compute average waiting time under FCFS and SJF, and state which performs better.", marks: 10, suggested_cos: ["CO2"], suggested_blooms: 3 },
  { id: "Q8", text: "Analyze the dining philosophers problem and design a semaphore-based solution that avoids deadlock.", marks: 10, suggested_cos: ["CO3"], suggested_blooms: 4 },
];

/** Bank questions per CO, used by the mock options factory. */
export const SAMPLE_BANK: Record<string, string[]> = {
  CO1: [
    "Describe the role of system calls with two examples.",
    "Explain context switching and the information saved in a process control block.",
  ],
  CO2: [
    "Compute turnaround times for Round Robin with quantum 2 on the given workload.",
    "Compare preemptive and non-preemptive priority scheduling with an example.",
  ],
  CO3: [
    "Solve the producer-consumer problem using counting semaphores.",
    "Given a resource allocation graph, determine whether the system is deadlocked.",
  ],
  CO4: [
    "For the given reference string, count page faults under LRU and FIFO with 3 frames.",
    "Evaluate when segmentation is preferable to paging, with two scenarios.",
  ],
  CO5: [
    "Compare contiguous, linked and indexed file allocation.",
    "For the given request queue, compute total head movement under SSTF and SCAN.",
  ],
};

/** Phrasing variants so Regenerate produces fresh questions. */
export const VARIANTS: string[] = [
  "for the workload given in the table below",
  "for a system running three interactive and two batch jobs",
  "using an example from a ticket booking system",
  "for a dual-core system with shared memory",
  "assuming a university lab with 40 client machines",
  "with reference to a streaming media server",
];
