import { NavLink, Outlet } from 'react-router-dom'

const NAV = [
  { to: '/', label: 'Evidence Timeline', end: true },
  { to: '/decisions', label: 'Decision Inspector' },
  { to: '/impact', label: 'Impact Inbox' },
]

export function AppShell() {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="border-b border-[color:var(--af-border)] bg-[color:var(--af-navy)] md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <div className="px-4 py-5">
          <p className="text-xs uppercase tracking-[0.22em] text-[color:var(--af-teal)]">
            AFTERFACT
          </p>
          <h1 className="mt-1 text-lg font-semibold tracking-tight">Investigation</h1>
          <p className="mt-2 text-xs text-[color:var(--af-muted)]">
            Three primary screens · UTC timestamps · live API
          </p>
        </div>
        <nav className="flex gap-1 px-2 pb-4 md:flex-col" aria-label="Primary">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                [
                  'rounded border px-3 py-2 text-sm transition',
                  isActive
                    ? 'border-[color:var(--af-teal)] bg-[color:var(--af-teal)]/15 text-[color:var(--af-teal)]'
                    : 'border-transparent text-[color:var(--af-muted)] hover:border-[color:var(--af-border)] hover:bg-[color:var(--af-panel)] hover:text-[color:var(--af-text)]',
                ].join(' ')
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
