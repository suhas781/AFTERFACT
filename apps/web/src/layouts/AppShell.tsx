import { NavLink, Outlet } from 'react-router-dom'

const NAV = [
  { to: '/', label: 'Evidence Timeline', end: true },
  { to: '/decisions', label: 'Decision Inspector' },
  { to: '/impact', label: 'Impact Inbox' },
]

export function AppShell() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-[color:var(--af-border)] bg-[color:var(--af-navy)]/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--af-teal)]">
              AFTERFACT
            </p>
            <h1 className="text-xl font-semibold tracking-tight">Investigation workspace</h1>
          </div>
          <nav className="flex flex-wrap gap-2" aria-label="Primary">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  [
                    'rounded border px-3 py-1.5 text-sm transition',
                    isActive
                      ? 'border-[color:var(--af-teal)] bg-[color:var(--af-teal)]/15 text-[color:var(--af-teal)]'
                      : 'border-[color:var(--af-border)] text-[color:var(--af-muted)] hover:border-[color:var(--af-teal)]/50 hover:text-[color:var(--af-text)]',
                  ].join(' ')
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  )
}
