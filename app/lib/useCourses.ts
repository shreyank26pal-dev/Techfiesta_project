"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchMappingCourses } from "./obeApi";

export interface CourseOption {
  id: string;
  code: string;
  title: string;
  status: string;
  academicYear: string;
}

export const DEFAULT_COURSE_ID = "cs301-2026";
const STORAGE_KEY = "acadiq.selectedCourseId";

export const FALLBACK_COURSES: CourseOption[] = [
  {
    id: "cs301-2026",
    code: "CS301",
    title: "Data Structures & Algorithms",
    status: "Draft",
    academicYear: "2026-27",
  },
  {
    id: "cs302-2026",
    code: "CS302",
    title: "Operating Systems",
    status: "Submitted",
    academicYear: "2026-27",
  },
  {
    id: "cs303-2026",
    code: "CS303",
    title: "Database Management Systems",
    status: "Locked",
    academicYear: "2026-27",
  },
  {
    id: "cs301-2025",
    code: "CS301",
    title: "Data Structures & Algorithms",
    status: "Approved",
    academicYear: "2025-26",
  },
];

export function useCourses() {
  const [courses, setCourses] = useState<CourseOption[]>(FALLBACK_COURSES);
  const [courseId, setCourseIdState] = useState<string>(DEFAULT_COURSE_ID);
  const [loading, setLoading] = useState(true);
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const setCourseId = useCallback((id: string) => {
    setCourseIdState(id);
    try {
      window.localStorage.setItem(STORAGE_KEY, id);
    } catch {
      // localStorage may be unavailable; selection still works for this session
    }
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const records = await fetchMappingCourses("FACULTY");
      const options: CourseOption[] = records.map((c) => ({
        id: c.course_id,
        code: c.course_code,
        title: c.course_title,
        status: c.status,
        academicYear: c.academic_year,
      }));
      if (options.length > 0) {
        setCourses(options);
        setOffline(false);
        setCourseIdState((prev) =>
          options.some((c) => c.id === prev) ? prev : options[0].id
        );
      }
    } catch (err) {
      setOffline(true);
      setError(
        err instanceof Error ? err.message : "Could not load courses from backend."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const stored = window.localStorage.getItem(STORAGE_KEY);
        if (!cancelled && stored) setCourseIdState(stored);
      } catch {
        // ignore
      }
      await load();
    })();
    return () => {
      cancelled = true;
    };
  }, [load]);

  const activeCourse = courses.find((c) => c.id === courseId) ?? courses[0];

  return {
    courses,
    courseId: activeCourse?.id ?? courseId,
    setCourseId,
    activeCourse,
    loading,
    offline,
    error,
    reload: load,
  };
}
