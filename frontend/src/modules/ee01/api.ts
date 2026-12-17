import { apiRequest } from '../../shared/api/client';
import type {
  ConceptGraphResponse,
  DemoUser,
  LearningPathResponse,
  MasteryItemDTO,
  PersistentDifficultyItemDTO,
  QuizStartResponse,
  QuizSubmitResponse,
  StudentDashboardResponse,
} from '../../shared/types/contracts';

export const CS301_COURSE_ID = 'course-cs301';

export function fetchStudentDashboard(user: DemoUser, courseId = CS301_COURSE_ID) {
  return apiRequest<StudentDashboardResponse>(
    `/learning/students/me/dashboard?course_id=${encodeURIComponent(courseId)}`,
    user,
  );
}

export function fetchStudentMastery(user: DemoUser, studentId: string, courseId = CS301_COURSE_ID) {
  return apiRequest<MasteryItemDTO[]>(
    `/learning/students/${encodeURIComponent(studentId)}/mastery?course_id=${encodeURIComponent(courseId)}`,
    user,
  );
}

export function fetchCourseConceptGraph(user: DemoUser, courseId = CS301_COURSE_ID, studentId?: string) {
  const qs = studentId ? `?student_id=${encodeURIComponent(studentId)}` : '';
  return apiRequest<ConceptGraphResponse>(`/learning/courses/${encodeURIComponent(courseId)}/graph${qs}`, user);
}

export function generateCoursePath(
  user: DemoUser,
  payload: {
    student_id: string;
    course_id: string;
    target_co_id: string;
    target_co_code: string;
    suspected_weak_concepts: string[];
    baseline_score_pct: number;
  },
) {
  return apiRequest<LearningPathResponse>('/learning/paths/generate', user, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function startStepQuiz(user: DemoUser, pathId: string, stepId: string) {
  return apiRequest<QuizStartResponse>(`/learning/paths/${pathId}/steps/${stepId}/quiz/start`, user, {
    method: 'POST',
  });
}

export function submitStepQuiz(
  user: DemoUser,
  attemptId: string,
  answers: Array<{ question_id: string; selected_index: number }>,
) {
  return apiRequest<QuizSubmitResponse>(`/learning/quizzes/${attemptId}/submit`, user, {
    method: 'POST',
    body: JSON.stringify({ answers }),
  });
}

export function fetchPersistentDifficulties(user: DemoUser, courseId = CS301_COURSE_ID) {
  return apiRequest<PersistentDifficultyItemDTO[]>(
    `/learning/courses/${encodeURIComponent(courseId)}/persistent-difficulties`,
    user,
  );
}
