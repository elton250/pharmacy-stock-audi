import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { api } from '../lib/api'
import type { VisionStatus } from '../lib/types'

type NavItem = { to: string; label: string; perm?: string; needsVision?: boolean }
type NavGroup = { title: string; items: NavItem[] }

const NAV_GROUPS: NavGroup[] = [
  {
    title: 'DAILY OPERATIONS',
    items: [
      { to: '/scan', label: 'Scan', perm: 'medicine:view' },
      { to: '/vision', label: 'Vision Scan', perm: 'medicine:view', needsVision: true },
      { to: '/medicines', label: 'Medicine Catalogue', perm: 'medicine:view' },
      { to: '/inventory', label: 'Inventory', perm: 'inventory:view' },
      { to: '/stock-in', label: 'Stock In', perm: 'inventory:transact' },
      { to: '/sales', label: 'Daily Sales', perm: 'inventory:transact' },
      { to: '/expenses', label: 'Daily Expenses', perm: 'inventory:transact' },
      { to: '/counting', label: 'Continuous Counting', perm: 'count:perform' },
    ],
  },
  {
    title: 'MONTHLY STOCK AUDIT',
    items: [
      { to: '/audits', label: 'Monthly Audit Workspace', perm: 'audit:view' },
    ],
  },
  {
    title: 'REPORTS & ADMIN',
    items: [
      { to: '/reports', label: 'Reports', perm: 'report:view' },
      { to: '/users', label: 'Users', perm: 'user:manage' },
      { to: '/audit-logs', label: 'Audit Log', perm: 'auditlog:view' },
    ],
  },
]

export default function Layout() {
  const { user, can, logout } = useAuth()
  const navigate = useNavigate()
  const [visionAvailable, setVisionAvailable] = useState(false)

  useEffect(() => {
    if (!can('medicine:view')) return
    let cancelled = false
    api
      .get<VisionStatus>('/api/vision/status')
      .then((value) => {
        if (!cancelled) setVisionAvailable(value?.enabled === true)
      })
      .catch(() => {
        if (!cancelled) setVisionAvailable(false)
      })
    return () => {
      cancelled = true
    }
  }, [can])

  const showVision = can('medicine:view') && visionAvailable

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">Rx</span>
          <div>
            <strong>Pharmacy Audit</strong>
            <div className="brand-sub">Stock Auditing System</div>
          </div>
        </div>
        <nav className="sidebar-nav">
          <NavLink to="/" end className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}>
            Dashboard
          </NavLink>
          {NAV_GROUPS.map((group) => {
            const visibleItems = group.items
              .filter((item) => !item.perm || can(item.perm))
              .filter((item) => !item.needsVision || showVision)
            if (!visibleItems.length) return null
            return (
              <section className="nav-group" key={group.title}>
                <div className="nav-group-title">{group.title}</div>
                {visibleItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
                  >
                    {item.label}
                  </NavLink>
                ))}
              </section>
            )
          })}
        </nav>
        <div className="sidebar-footer">
          <div className="user-chip">
            <div className="avatar">{(user?.username ?? '?')[0].toUpperCase()}</div>
            <div>
              <div className="user-name">{user?.full_name || user?.username}</div>
              <div className="user-roles">{user?.roles.map((r) => r.name).join(', ')}</div>
            </div>
          </div>
          <button className="btn btn-ghost btn-block" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}
