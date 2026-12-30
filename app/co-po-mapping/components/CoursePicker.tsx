"use client";

import Button from "../../components/Button";
import type { CourseMatrixRecord, CourseStatus } from "../types";
import styles from "./CoursePicker.module.css";

export interface CoursePickerProps {
  courses: CourseMatrixRecord[];
  academicYears: string[];
  selectedYear: string;
  onSelectYear: (year: string) => void;
  selectedCourseId: string | null;
  onSelectCourse: (courseId: string) => void;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

const STATUS_DOT_CLASS: Record<CourseStatus, string> = {
  Draft: styles.dotDraft,
  Submitted: styles.dotSubmitted,
  Approved: styles.dotApproved,
  Locked: styles.dotLocked,
};

export default function CoursePicker({
  courses,
  academicYears,
  selectedYear,
  onSelectYear,
  selectedCourseId,
  onSelectCourse,
  loading,
  error,
  onRetry,
}: CoursePickerProps) {
  const yearCourses = courses.filter((c) => c.academic_year === selectedYear);

  return (
    <section
      aria-label="Course picker"
      className={`${styles.container} aurora-top`}
    >
      <div className={styles.headerRow}>
        <h2 className="type-title-lg">Courses for academic year</h2>
        <label className={styles.yearLabel}>
          <span className="type-label-sm">Academic year</span>
          <select
            value={selectedYear}
            onChange={(e) => onSelectYear(e.target.value)}
            className={styles.yearSelect}
          >
            {academicYears.map((yr) => (
              <option key={yr} value={yr}>
                {yr}
              </option>
            ))}
          </select>
        </label>
      </div>

      {loading && (
        <div className={styles.stateBox} role="status" aria-live="polite">
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
        </div>
      )}

      {!loading && error && (
        <div className={styles.errorBox} role="alert">
          <p className="type-body-md">{error}</p>
          <Button variant="secondary" onClick={onRetry}>
            Retry loading courses
          </Button>
        </div>
      )}

      {!loading && !error && yearCourses.length === 0 && (
        <div className={styles.stateBox}>
          <p className="type-body-md">
            No courses found for {selectedYear}. Import an Excel template or
            switch academic year.
          </p>
        </div>
      )}

      {!loading && !error && yearCourses.length > 0 && (
        <div className={styles.courseList} role="list">
          {yearCourses.map((course) => {
            const active = course.course_id === selectedCourseId;
            return (
              <button
                key={course.course_id}
                type="button"
                role="listitem"
                onClick={() => onSelectCourse(course.course_id)}
                className={[
                  styles.courseRow,
                  active ? styles.courseRowActive : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
              >
                <span className={styles.courseIdentity}>
                  <span className={styles.courseName}>
                    {course.course_code} — {course.course_title}
                  </span>
                  <span className={styles.courseMeta}>
                    {course.department} · {course.version}
                    {course.approved_at
                      ? ` · Approved ${course.approved_at}`
                      : ""}
                  </span>
                </span>
                <span className={styles.statusIndicator}>
                  <span
                    className={`${styles.dot} ${STATUS_DOT_CLASS[course.status]}`}
                    aria-hidden="true"
                  />
                  <span className="type-label-sm">{course.status}</span>
                </span>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
