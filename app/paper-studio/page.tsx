import type { Metadata } from "next";
import PaperStudio from "./PaperStudio";

export const metadata: Metadata = {
  title: "Question Factory — rubric.cloud",
  description:
    "Build a question paper with live CO coverage, the every-choice check and AI question options.",
};

export default function Page() {
  return <PaperStudio />;
}
