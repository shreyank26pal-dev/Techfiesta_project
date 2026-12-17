export type UserRole = 'ADMIN' | 'FACULTY' | 'HOD' | 'IQAC' | 'STUDENT';

export type DataProvenance = 'OBSERVED' | 'AI_SUGGESTED' | 'APPROVED' | 'PREDICTED';

export type DifficultyTier = 'EASY' | 'MEDIUM' | 'HARD';

export interface DemoUser {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  roll_number?: string | null;
}

export interface ResourceItem {
  title: string;
  resource_type: string;
  url_or_ref: string;
  summary: string;
  source: string;
}

export interface ConceptNodeDTO {
  id: string;
  course_id: string;
  name: string;
  slug: string;
  description: string;
  difficulty_base: number;
  learning_resources: ResourceItem[];
  co_codes: string[];
  mastery_score: number | null;
  provenance: string | null;
}

export interface ConceptEdgeDTO {
  id: string;
  prerequisite_concept_id: string;
  dependent_concept_id: string;
  strength: number;
}

export interface ConceptCOLinkDTO {
  concept_id: string;
  co_id: string;
  co_code: string;
  relevance_weight: number;
}

export interface ConceptGraphResponse {
  course_id: string;
  nodes: ConceptNodeDTO[];
  edges: ConceptEdgeDTO[];
  co_links: ConceptCOLinkDTO[];
}

export interface MasteryItemDTO {
  concept_id: string;
  concept_name: string;
  slug: string;
  co_codes: string[];
  mastery_score: number;
  provenance: string;
  attempts_count: number;
  consecutive_failures: number;
  persistent_difficulty: boolean;
}

export interface PathStepDTO {
  id: string;
  step_order: number;
  concept_id: string;
  concept_name: string;
  step_type: 'DIAGNOSTIC' | 'CONCEPT_REVIEW' | 'ADAPTIVE_PRACTICE' | 'REASSESSMENT';
  title: string;
  target_difficulty: DifficultyTier;
  status: 'LOCKED' | 'ACTIVE' | 'DONE';
  resources: ResourceItem[];
}

export interface LearningPathResponse {
  id: string;
  student_id: string;
  course_id: string;
  intervention_id: string | null;
  target_co_id: string;
  target_co_code: string;
  diagnosed_root_concept_id: string | null;
  diagnosed_root_concept_name: string | null;
  explanation: string;
  baseline_score_pct: number;
  reassessment_score_pct: number | null;
  status: string;
  created_at: string;
  steps: PathStepDTO[];
}

export interface StudentDashboardResponse {
  student_id: string;
  course_id: string;
  average_mastery: number;
  weak_concepts_count: number;
  persistent_difficulty_count: number;
  mastery_items: MasteryItemDTO[];
  learning_paths: LearningPathResponse[];
}

export interface QuizQuestionPublicDTO {
  question_id: string;
  concept_id: string;
  concept_name: string;
  difficulty: DifficultyTier;
  bloom_level: string;
  prompt: string;
  options: string[];
  hint: string;
}

export interface QuizStartResponse {
  attempt_id: string;
  path_id: string;
  step_id: string;
  attempt_mode: string;
  initial_difficulty: DifficultyTier;
  questions: QuizQuestionPublicDTO[];
}

export interface QuestionFeedbackDTO {
  question_id: string;
  concept_name: string;
  difficulty: string;
  is_correct: boolean;
  selected_index: number;
  correct_index: number;
  explanation: string;
}

export interface QuizSubmitResponse {
  attempt_id: string;
  path_id: string;
  step_id: string;
  attempt_mode: string;
  score_pct: number;
  difficulty_progression: string[];
  diagnosed_root_concept_name: string | null;
  improvement_delta_pct: number | null;
  persistent_difficulty_flagged: boolean;
  path_status: string;
  feedback: QuestionFeedbackDTO[];
}

export interface PersistentDifficultyItemDTO {
  student_id: string;
  student_name: string;
  concept_id: string;
  concept_name: string;
  mastery_score: number;
  attempts_count: number;
  consecutive_failures: number;
}
