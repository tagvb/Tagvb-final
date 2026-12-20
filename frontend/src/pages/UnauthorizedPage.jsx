import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function UnauthorizedPage() {
  const { user, getRoleDashboardPath } = useAuth();

  return (
    <div className="auth-wrapper">
      <div className="card">
        <span className="badge badge-danger">403 Forbidden</span>
        <h1 className="page-title" style={{ marginTop: "0.75rem" }}>
          Access Restricted
        </h1>
        <p className="page-subtitle" style={{ marginBottom: "1.25rem" }}>
          Your current role does not have permission to open this workspace.
        </p>
        <Link
          to={user ? getRoleDashboardPath(user.role) : "/"}
          className="btn btn-primary"
        >
          Return to My Workspace
        </Link>
      </div>
    </div>
  );
}
