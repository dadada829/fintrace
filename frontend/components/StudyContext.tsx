"use client";

import { createContext, useContext, useEffect } from "react";

export type Study = { name: string; detail?: string };
export const StudyContext = createContext<((study: Study | null) => void) | null>(null);

export function useStudyCard(name?: string | null, detail?: string) {
  const setStudy = useContext(StudyContext);
  useEffect(() => {
    if (!setStudy || !name) return;
    setStudy({ name, detail });
    return () => setStudy(null);
  }, [setStudy, name, detail]);
}
