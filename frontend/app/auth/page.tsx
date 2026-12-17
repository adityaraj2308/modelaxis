"use client";
import Link from "next/link";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
export default function Auth() {
  const [register, setRegister] = useState(true),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const router = useRouter();
  const [google, setGoogle] = useState(false);
  useEffect(() => {
    api<{ google: boolean }>("/api/auth/options")
      .then((v) => setGoogle(v.google))
      .catch(() => {});
  }, []);
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");
    setBusy(true);
    const data = new FormData(e.currentTarget);
    try {
      await api(`/api/auth/${register ? "register" : "login"}`, {
        method: "POST",
        body: JSON.stringify(Object.fromEntries(data)),
      });
      router.push("/workspace");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="auth">
      <div className="eyebrow">YOUR INFERENCE STARTS HERE</div>
      <h1>{register ? "Make room for better models." : "Welcome back."}</h1>
      <p className="muted small">
        {register
          ? "Create your account and first workspace. No payment details required."
          : "Sign in to your ModelAxis workspace."}
      </p>
      <form className="panel" onSubmit={submit}>
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        <label>
          Email address
          <input
            type="email"
            name="email"
            required
            autoComplete="email"
            placeholder="you@company.com"
          />
        </label>
        <label>
          Password
          <input
            type="password"
            name="password"
            required
            minLength={12}
            maxLength={128}
            autoComplete={register ? "new-password" : "current-password"}
            placeholder="At least 12 characters"
          />
        </label>
        {register && (
          <label>
            Workspace name
            <input
              name="workspace"
              required
              maxLength={80}
              placeholder="Acme engineering"
            />
          </label>
        )}
        <Button disabled={busy} type="submit">
          {busy ? "Working…" : register ? "Create workspace" : "Sign in"}
        </Button>
      </form>
      <div className="auth-options">
        <Link href="/account/recovery">Forgot password?</Link>
        {google && <a href="/backend/api/auth/google">Continue with Google</a>}
      </div>
      <p className="auth-switch">
        {register ? "Already have an account?" : "New to ModelAxis?"}{" "}
        <button
          onClick={() => {
            setRegister(!register);
            setError("");
          }}
        >
          {register ? "Sign in" : "Create an account"}
        </button>
      </p>
    </div>
  );
}
