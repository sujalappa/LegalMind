import { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import AuthLayout from "../components/auth/AuthLayout";
import Input from "../components/ui/Input";
import Button from "../components/ui/Button";
import { useAuth } from "../auth/AuthContext";
import type { ApiError } from "../api/client";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  
  const [emailOrUsername, setEmailOrUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Get the redirect path from location state or default to /dashboard
  const fromPath = (location.state as any)?.from?.pathname || "/dashboard";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!emailOrUsername.trim() || !password.trim()) {
      setError("Please fill out all fields.");
      return;
    }

    setError(null);
    setLoading(true);

    try {
      await login({
        email_or_username: emailOrUsername.trim(),
        password,
      });
      navigate(fromPath, { replace: true });
    } catch (err: any) {
      const apiErr = err as ApiError;
      setError(apiErr.detail || "Invalid credentials. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      mode="login"
      title="Welcome back"
      subtitle="Sign in securely to access your adaptive Bar Exam study queue."
      footer={
        <p className="u-muted" style={{ textAlign: "center", fontSize: "0.875rem" }}>
          Don't have an account?{" "}
          <Link to="/signup" className="link" style={{ color: "var(--accent-primary)", textDecoration: "none", fontWeight: 500 }}>
            Sign up
          </Link>
        </p>
      }
    >
      <form onSubmit={handleSubmit} className="layout-stack layout-stack--md" style={{ gap: 'var(--space-4)', display: 'flex', flexDirection: 'column' }}>
        {error ? (
          <div
            style={{
              padding: "var(--space-3)",
              background: "rgba(255, 127, 139, 0.15)",
              border: "1px solid var(--danger-strong)",
              borderRadius: "var(--radius-sm)",
              color: "var(--danger-strong)",
              fontSize: "0.875rem",
            }}
          >
            {error}
          </div>
        ) : null}

        <Input
          label="Email or Username"
          type="text"
          placeholder="Enter email or username"
          value={emailOrUsername}
          onChange={(e) => setEmailOrUsername(e.target.value)}
          required
          autoFocus
        />

        <Input
          label="Password"
          type="password"
          placeholder="Enter your password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <Button type="submit" fullWidth loading={loading} loadingLabel="Signing in...">
          Sign In
        </Button>
      </form>
    </AuthLayout>
  );
}

