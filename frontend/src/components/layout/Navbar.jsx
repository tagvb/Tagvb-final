import { useCallback, useEffect, useRef, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { notificationService } from "../../services/notificationService";
import { formatDateTime } from "../../utils/formatters";
import {
  BellIcon,
  BrandLogoIcon,
  ChevronDownIcon,
  CloseIcon,
  MenuIcon,
} from "../common/Icons";

const ROLE_TOP_LINKS = {
  customer: [
    { to: "/customer/dashboard", label: "Dashboard", end: true },
    { to: "/customer/events", label: "Events & GA" },
    { to: "/customer/vendors", label: "Explore Vendors" },
    { to: "/customer/bookings", label: "Bookings" },
  ],
  vendor: [
    { to: "/vendor/dashboard", label: "Dashboard", end: true },
    { to: "/vendor/bookings", label: "Bookings" },
    { to: "/vendor/services", label: "Services" },
    { to: "/vendor/availability", label: "Availability" },
  ],
  admin: [
    { to: "/admin/dashboard", label: "Overview", end: true },
    { to: "/admin/vendors", label: "Vendors" },
    { to: "/admin/bookings", label: "Bookings" },
    { to: "/admin/trust-scores", label: "Trust Scores" },
  ],
};

function getInitials(name) {
  if (!name) return "U";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function Navbar() {
  const { isAuthenticated, user, logout, getRoleDashboardPath } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [unreadCount, setUnreadCount] = useState(0);
  const [recentNotifs, setRecentNotifs] = useState([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const navRightRef = useRef(null);

  const fetchNotifications = useCallback(async () => {
    if (!isAuthenticated) {
      setUnreadCount(0);
      setRecentNotifs([]);
      return;
    }
    try {
      const res = await notificationService.list(false);
      setUnreadCount(res.unread_count || 0);
      setRecentNotifs((res.items || []).slice(0, 5));
    } catch {
      // Ignore transient network errors in header polling
    }
  }, [isAuthenticated]);

  useEffect(() => {
    fetchNotifications();
  }, [fetchNotifications, location.pathname]);

  useEffect(() => {
    const onNotifUpdate = () => fetchNotifications();
    window.addEventListener("tagvb:notifications-updated", onNotifUpdate);
    return () => window.removeEventListener("tagvb:notifications-updated", onNotifUpdate);
  }, [fetchNotifications]);

  useEffect(() => {
    setNotifOpen(false);
    setProfileOpen(false);
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (navRightRef.current && !navRightRef.current.contains(e.target)) {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setNotifOpen(false);
        setProfileOpen(false);
        setMobileOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  const handleMarkRead = async (notif) => {
    if (!notif.is_read) {
      try {
        await notificationService.markRead(notif.id);
        await fetchNotifications();
      } catch {
        // ignore
      }
    }
    setNotifOpen(false);
    if (notif.link_path) {
      navigate(notif.link_path);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationService.markAllRead();
      await fetchNotifications();
    } catch {
      // ignore
    }
  };

  const handleLogout = () => {
    setProfileOpen(false);
    setNotifOpen(false);
    logout();
    navigate("/login", { replace: true });
  };

  const roleLinks = user ? ROLE_TOP_LINKS[user.role] || [] : [];
  const profilePath = user ? `/${user.role}/profile` : "/login";

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <div className="navbar-left">
          <Link
            to={isAuthenticated && user ? getRoleDashboardPath(user.role) : "/"}
            className="brand-link"
          >
            <span className="brand-mark">
              <BrandLogoIcon size={20} />
            </span>
            <span className="brand-text-group">
              <span className="brand-title">TAG-VB</span>
              <span className="brand-tagline">Trust-Aware Vendor Bundling</span>
            </span>
          </Link>

          {isAuthenticated && user && (
            <nav className="nav-primary-links" aria-label="Primary navigation">
              {roleLinks.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `nav-link-item ${isActive ? "active" : ""}`}
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          )}
        </div>

        <div className="navbar-right" ref={navRightRef}>
          {isAuthenticated && user ? (
            <>
              {/* Notifications Dropdown */}
              <div className="dropdown-anchor">
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Notifications"
                  aria-expanded={notifOpen}
                  onClick={() => {
                    setNotifOpen((prev) => !prev);
                    setProfileOpen(false);
                    fetchNotifications();
                  }}
                >
                  <BellIcon size={18} />
                  {unreadCount > 0 && (
                    <span className="notif-dot-badge">
                      {unreadCount > 99 ? "99+" : unreadCount}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div className="dropdown-panel" role="region" aria-label="Recent notifications">
                    <div className="dropdown-header">
                      <strong style={{ fontSize: "0.9rem" }}>
                        Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
                      </strong>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={handleMarkAllRead}
                        >
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="dropdown-list">
                      {recentNotifs.length === 0 ? (
                        <div style={{ padding: "1.25rem 1rem", textAlign: "center" }} className="muted-text">
                          No notifications yet.
                        </div>
                      ) : (
                        recentNotifs.map((n) => (
                          <button
                            key={n.id}
                            type="button"
                            className={`dropdown-notif-item ${!n.is_read ? "unread" : ""}`}
                            style={{
                              width: "100%",
                              textAlign: "left",
                              border: "none",
                              borderBottom: "1px solid var(--border-color)",
                              background: !n.is_read ? "#f8faff" : "#ffffff",
                              cursor: "pointer",
                            }}
                            onClick={() => handleMarkRead(n)}
                          >
                            <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem" }}>
                              <strong style={{ fontSize: "0.84rem", color: "var(--text-primary)" }}>
                                {n.title}
                              </strong>
                              {!n.is_read && <span className="badge badge-role">New</span>}
                            </div>
                            <span className="muted-text" style={{ fontSize: "0.78rem" }}>
                              {n.message}
                            </span>
                            <span style={{ fontSize: "0.72rem", color: "var(--text-muted)" }}>
                              {formatDateTime(n.created_at)}
                            </span>
                          </button>
                        ))
                      )}
                    </div>
                    <div className="dropdown-footer">
                      <Link to="/notifications" onClick={() => setNotifOpen(false)}>
                        View all notifications &rarr;
                      </Link>
                    </div>
                  </div>
                )}
              </div>

              {/* Profile Menu Dropdown */}
              <div className="dropdown-anchor">
                <button
                  type="button"
                  className="profile-trigger"
                  aria-label="User menu"
                  aria-expanded={profileOpen}
                  onClick={() => {
                    setProfileOpen((prev) => !prev);
                    setNotifOpen(false);
                  }}
                >
                  <span className="avatar-circle">{getInitials(user.full_name)}</span>
                  <span className="profile-trigger-meta">
                    <span className="profile-trigger-name">{user.full_name}</span>
                    <span className="profile-trigger-role">{user.role}</span>
                  </span>
                  <ChevronDownIcon size={15} />
                </button>

                {profileOpen && (
                  <div className="dropdown-panel narrow" role="menu">
                    <div className="dropdown-header" style={{ flexDirection: "column", alignItems: "flex-start", gap: "0.15rem" }}>
                      <strong style={{ fontSize: "0.88rem" }}>{user.full_name}</strong>
                      <span className="muted-text" style={{ fontSize: "0.76rem", wordBreak: "break-all" }}>
                        {user.email}
                      </span>
                    </div>
                    <Link
                      to={getRoleDashboardPath(user.role)}
                      className="dropdown-menu-item"
                      role="menuitem"
                      onClick={() => setProfileOpen(false)}
                    >
                      Workspace Dashboard
                    </Link>
                    <Link
                      to={profilePath}
                      className="dropdown-menu-item"
                      role="menuitem"
                      onClick={() => setProfileOpen(false)}
                    >
                      Profile &amp; Settings
                    </Link>
                    <Link
                      to="/notifications"
                      className="dropdown-menu-item"
                      role="menuitem"
                      onClick={() => setProfileOpen(false)}
                    >
                      <span>Notifications</span>
                      {unreadCount > 0 && <span className="badge badge-role">{unreadCount}</span>}
                    </Link>
                    <button
                      type="button"
                      className="dropdown-menu-item danger"
                      role="menuitem"
                      onClick={handleLogout}
                    >
                      Sign Out
                    </button>
                  </div>
                )}
              </div>

              {/* Mobile Hamburger */}
              <button
                type="button"
                className="icon-btn mobile-menu-btn"
                aria-label={mobileOpen ? "Close menu" : "Open menu"}
                aria-expanded={mobileOpen}
                onClick={() => setMobileOpen((prev) => !prev)}
              >
                {mobileOpen ? <CloseIcon size={18} /> : <MenuIcon size={18} />}
              </button>
            </>
          ) : (
            <div className="inline-actions">
              <Link to="/login" className="btn btn-secondary">
                Sign In
              </Link>
              <Link to="/register" className="btn btn-primary">
                Get Started
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Responsive Mobile Navigation Drawer */}
      {isAuthenticated && user && (
        <nav className={`mobile-drawer ${mobileOpen ? "open" : ""}`} aria-label="Mobile navigation">
          {roleLinks.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `nav-link-item ${isActive ? "active" : ""}`}
            >
              {item.label}
            </NavLink>
          ))}
          <NavLink
            to={profilePath}
            className={({ isActive }) => `nav-link-item ${isActive ? "active" : ""}`}
          >
            Profile &amp; Settings
          </NavLink>
          <NavLink
            to="/notifications"
            className={({ isActive }) => `nav-link-item ${isActive ? "active" : ""}`}
          >
            Notifications {unreadCount > 0 ? `(${unreadCount})` : ""}
          </NavLink>
        </nav>
      )}
    </header>
  );
}
