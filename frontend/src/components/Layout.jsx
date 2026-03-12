import { NavLink } from 'react-router-dom'
import { BarChart3, Search, Kanban, Radio, TrendingUp } from 'lucide-react'

const NAV = [
  { to: '/', label: 'Dashboard', icon: BarChart3 },
  { to: '/analyze', label: 'Analyze', icon: Search },
  { to: '/pipeline', label: 'Pipeline', icon: Kanban },
  { to: '/monitors', label: 'Monitors', icon: Radio },
  { to: '/stats', label: 'Stats', icon: TrendingUp },
]

export default function Layout({ children }) {
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col py-6 px-4 shrink-0">
        <h1 className="text-xl font-bold text-emerald-400 mb-8 px-2">FlipRadar</h1>
        <nav className="flex flex-col gap-1">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-emerald-500/15 text-emerald-400'
                    : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200'
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-8 overflow-auto">{children}</main>
    </div>
  )
}
