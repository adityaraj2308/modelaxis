"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
export default function Account({
  params,
}: {
  params: Promise<{ action: string }>;
}) {
  const { action } = use(params);
  const [token, setToken] = useState(""),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    setToken(new URLSearchParams(location.hash.slice(1)).get("token") || "");
    history.replaceState(null, "", location.pathname);
  }, []);
  return (
    <div className="auth">
      <h1>
        {action === "reset"
          ? "Reset your password"
          : action === "invitation"
            ? "Join your workspace"
            : "Recover your account"}
      </h1>
      <p className="muted small">
        {action === "invitation"
          ? "Sign in using the invited email address before accepting."
          : "Recovery links expire and can only be used once."}
      </p>
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {message && (
        <div className="success" role="status">
          {message}
        </div>
      )}
      <form
        className="panel"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError("");
          const f = new FormData(e.currentTarget);
          try {
            const result = await api<{ message?: string }>(
              action === "reset"
                ? "/api/auth/reset"
                : action === "invitation"
                  ? "/api/invitations/accept"
                  : "/api/auth/recovery",
              {
                method: "POST",
                body: JSON.stringify(
                  action === "reset"
                    ? { token, password: f.get("password") }
                    : action === "invitation"
                      ? { token }
                      : { email: f.get("email") },
                ),
              },
            );
            setMessage(
              result.message || "Invitation accepted. Open your workspace.",
            );
          } catch (e) {
            setError((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        {action === "reset" ? (
          <label>
            New password
            <input
              name="password"
              type="password"
              minLength={12}
              required
              autoComplete="new-password"
            />
          </label>
        ) : action !== "invitation" ? (
          <label>
            Email address
            <input type="email" name="email" required />
          </label>
        ) : null}
        <Button disabled={busy}>
          {busy
            ? "Working…"
            : action === "reset"
              ? "Reset password"
              : action === "invitation"
                ? "Accept invitation"
                : "Send recovery link"}
        </Button>
      </form>
      <Link className="link small" href="/auth">
        Return to sign in
      </Link>{" "}
      ·{" "}
      <Link className="link small" href="/workspace">
        Open workspace
      </Link>
    </div>
  );
}
