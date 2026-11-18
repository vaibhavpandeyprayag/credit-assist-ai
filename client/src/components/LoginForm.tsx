import { useState, type FormEvent } from "react";
import { useLocation } from "react-router-dom";
import { login } from "../api";
import type { Portal, Session } from "../types";
import { EyeIcon, EyeOffIcon, LockIcon, UserIcon } from "./icons";

interface LoginFormProps {
  portal: Portal;
  onSuccess: (session: Session) => void;
  /** "rm" = friendly rounded style, "staff" = compact formal style */
  variant: "rm" | "staff";
}

export default function LoginForm({ portal, onSuccess, variant }: LoginFormProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  // Set when the app signs you out, e.g. "Your session has expired."
  const notice = (useLocation().state as { notice?: string } | null)?.notice;

  const friendly = variant === "rm";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError("Please enter your username and password.");
      return;
    }
    setError("");
    setLoading(true);
    try {
      onSuccess(await login(username.trim(), password, portal));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setLoading(false);
    }
  }

  const fieldWrap = "relative mt-1.5";
  const input =
    "w-full border border-line bg-white py-3 pl-11 pr-4 text-charcoal placeholder:text-charcoal/40 " +
    "transition focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/20 " +
    (friendly ? "rounded-xl" : "rounded-md");
  const icon = "pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-charcoal/50";

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate>
      {notice && !error && (
        <p role="status" className="rounded-lg border border-primary/30 bg-primary/10 px-3 py-2 text-sm text-deep">
          {notice}
        </p>
      )}

      <div>
        <label htmlFor="username" className="text-sm font-medium">
          Username
        </label>
        <div className={fieldWrap}>
          <UserIcon className={icon} />
          <input
            id="username"
            type="text"
            autoComplete="username"
            placeholder="Enter your username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            className={input}
          />
        </div>
      </div>

      <div>
        <label htmlFor="password" className="text-sm font-medium">
          Password
        </label>
        <div className={fieldWrap}>
          <LockIcon className={icon} />
          <input
            id="password"
            type={show ? "text" : "password"}
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={input + " pr-12"}
          />
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            aria-label={show ? "Hide password" : "Show password"}
            aria-pressed={show}
            className="absolute right-3 top-1/2 -translate-y-1/2 rounded-md p-1 text-charcoal/60 hover:text-primary focus:outline-none focus:ring-2 focus:ring-primary/40"
          >
            {show ? <EyeOffIcon /> : <EyeIcon />}
          </button>
        </div>
      </div>

      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
        >
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={loading}
        className={
          "w-full bg-primary px-4 py-3 font-semibold text-white transition hover:bg-deep " +
          "focus:outline-none focus:ring-4 focus:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-70 " +
          (friendly ? "rounded-xl shadow-lg shadow-primary/30 hover:-translate-y-0.5" : "rounded-md")
        }
      >
        {loading ? "Signing in..." : "Sign in"}
      </button>
    </form>
  );
}
