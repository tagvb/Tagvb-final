import { useState } from "react";
import { NavLink } from "react-router-dom";
import { SidebarToggleIcon } from "../common/Icons";

export default function RoleWorkspaceLayout({ roleLabel, navItems, children }) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className={`workspace-grid ${collapsed ? "collapsed" : ""}`}>
      <aside className="workspace-sidebar card">
        <div className="sidebar-header-row">
          <span className="sidebar-title">{roleLabel} Workspace</span>
          <button
            type="button"
            className="sidebar-collapse-btn"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => setCollapsed((prev) => !prev)}
          >
            <SidebarToggleIcon collapsed={collapsed} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label={`${roleLabel} workspace navigation`}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              title={item.label}
              className={({ isActive }) => `sidebar-link ${isActive ? "active" : ""}`}
            >
              {item.icon ? <span aria-hidden="true">{item.icon}</span> : null}
              <span className="sidebar-link-label">{item.label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="workspace-content">{children}</div>
    </div>
  );
}
