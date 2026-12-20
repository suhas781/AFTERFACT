import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from './layouts/AppShell'
import { DecisionInspectorPage } from './pages/DecisionInspectorPage'
import { EvidenceTimelinePage } from './pages/EvidenceTimelinePage'
import { ImpactInboxPage } from './pages/ImpactInboxPage'

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<EvidenceTimelinePage />} />
        <Route path="decisions" element={<DecisionInspectorPage />} />
        <Route path="decisions/:decisionId" element={<DecisionInspectorPage />} />
        <Route path="impact" element={<ImpactInboxPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
