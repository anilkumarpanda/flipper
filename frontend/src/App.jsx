import { Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Analyze from './pages/Analyze'
import Pipeline from './pages/Pipeline'
import Monitors from './pages/Monitors'
import Stats from './pages/Stats'

function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analyze" element={<Analyze />} />
        <Route path="/pipeline" element={<Pipeline />} />
        <Route path="/monitors" element={<Monitors />} />
        <Route path="/stats" element={<Stats />} />
      </Routes>
    </Layout>
  )
}

export default App
