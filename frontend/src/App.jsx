import { lazy, Suspense } from "react"
import { Navigate, Route, Routes } from "react-router-dom"
import { InstrumentFrame } from "@/components/layout/InstrumentFrame"
import { LoadingNote } from "@/components/ui/Notice"
import { Overview } from "@/pages/Overview"
import { RunRegister } from "@/pages/RunRegister"
import { RunShell } from "@/pages/run/RunShell"

const RunSummary = lazy(() => import("@/pages/run/RunSummary").then((module) => ({ default: module.RunSummary })))
const MetricsBoard = lazy(() => import("@/pages/run/MetricsBoard").then((module) => ({ default: module.MetricsBoard })))
const CaseExplorer = lazy(() => import("@/pages/run/CaseExplorer").then((module) => ({ default: module.CaseExplorer })))
const TraceLab = lazy(() => import("@/pages/run/TraceLab").then((module) => ({ default: module.TraceLab })))
const FailureAnalysis = lazy(() => import("@/pages/run/FailureAnalysis").then((module) => ({ default: module.FailureAnalysis })))
const Compare = lazy(() => import("@/pages/Compare").then((module) => ({ default: module.Compare })))

export default function App() {
  return (
    <InstrumentFrame>
      <Suspense fallback={<LoadingNote />}>
      <Routes>
        <Route path="/" element={<Overview />} />
        <Route path="/runs" element={<RunRegister />} />
        <Route path="/compare" element={<Compare />} />
        <Route path="/runs/:runId" element={<RunShell />}>
          <Route index element={<RunSummary />} />
          <Route path="metrics" element={<MetricsBoard />} />
          <Route path="cases" element={<CaseExplorer />} />
          <Route path="cases/:ordinal" element={<CaseExplorer />} />
          <Route path="traces" element={<TraceLab />} />
          <Route path="traces/:ordinal" element={<TraceLab />} />
          <Route path="failures" element={<FailureAnalysis />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </InstrumentFrame>
  )
}
