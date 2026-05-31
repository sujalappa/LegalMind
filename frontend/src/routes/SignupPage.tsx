import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthLayout from "../components/auth/AuthLayout";
import Input from "../components/ui/Input";
import Button from "../components/ui/Button";
import { useAuth } from "../auth/AuthContext";
import type { ApiError } from "../api/client";

export default function SignupPage() {
  const { signup } = useAuth();
  const navigate = useNavigate();
  
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !username.trim() || !password.trim()) {
      setError("Please fill out all fields.");
      return;
    }

    setError(null);
    setLoading(true);

    try {
      await signup({
        email: email.trim(),
        username: username.trim(),
        password,
      });
      navigate("/dashboard", { replace: true });
    } catch (err: any) {
      const apiErr = err as ApiError;
      setError(apiErr.detail || "Registration failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout
      mode="signup"
      title="Create account"
      subtitle="Get started with spaced-repetition mastery across core legal subjects."
      footer={
        <p className="u-muted" style={{ textAlign: "center", fontSize: "0.875rem" }}>
          Already have an account?{" "}
          <Link to="/login" className="link" style={{ color: "var(--accent-primary)", textDecoration: "none", fontWeight: 500 }}>
            Sign in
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
          label="Email Address"
          type="email"
          placeholder="Enter email address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
          autoFocus
        />

        <Input
          label="Username"
          type="text"
          placeholder="Choose a username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          required
        />

        <Input
          label="Password"
          type="password"
          placeholder="Choose a password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <Button type="submit" fullWidth loading={loading} loadingLabel="Creating account...">
          Sign Up
        </Button>
      </form>
    </AuthLayout>
  );
}

