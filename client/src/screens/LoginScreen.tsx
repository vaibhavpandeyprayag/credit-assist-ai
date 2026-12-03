import { useEffect, useRef, useState, type FormEvent } from "react";
import { Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { homeFor, useAuth } from "../auth/AuthContext";
import { BriefcaseIcon, ChartIcon, EyeIcon, EyeOffIcon, FileIcon, LockIcon, ScaleIcon, ShieldCheckIcon, SparkIcon, UserIcon } from "../components/icons";
import type { Role } from "../types";

const ROLES: { id: Role; label: string; hint: string; placeholder: string; Icon: typeof UserIcon }[] = [
  { id: "rm", label: "Relationship Manager", hint: "Originate and submit applications", placeholder: "e.g. rm1", Icon: BriefcaseIcon },
  { id: "uw", label: "Underwriter", hint: "Review and decide applications", placeholder: "e.g. uw1", Icon: ScaleIcon },
  { id: "admin", label: "Admin", hint: "Monitor system observability", placeholder: "e.g. admin", Icon: ChartIcon },
];

const FEATURES = [
  { Icon: SparkIcon, title: "Policy-grounded answers", text: "Every answer cites the bank's own policy documents." },
  { Icon: FileIcon, title: "Documents read for you", text: "Uploads are classified and their fields extracted." },
  { Icon: ShieldCheckIcon, title: "Eligibility checked in code", text: "Rules are applied deterministically, with sources." },
];

const INPUT =
  "w-full rounded-xl border border-line bg-white py-3 pl-11 pr-4 text-[15px] text-charcoal placeholder:text-charcoal/40 transition " +
  "focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15";

/** Sign-in for Relationship Managers and Underwriters. */
export default function LoginScreen() {
  const { user, login, notice } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const role: Role = ROLES.find((r) => r.id === params.get("as"))?.id ?? "rm";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const userRef = useRef<HTMLInputElement>(null);

  useEffect(() => userRef.current?.focus(), [role]);

  if (user) return <Navigate to={homeFor(user.role)} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError("Enter your username and password.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const u = await login(username.trim(), password, role);
      navigate(homeFor(u.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed. Please try again.");
      setBusy(false);
    }
  }

  const message = error || notice;

  return (
    <div className="flex min-h-dvh bg-surface">
      {/* ---------- brand panel ---------- */}
      <aside className="relative hidden w-[44%] max-w-xl flex-col justify-between overflow-hidden bg-gradient-to-br from-charcoal via-[#123a52] to-deep p-12 text-white lg:flex">
        <div aria-hidden className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-primary/25 blur-3xl" />
        <div aria-hidden className="pointer-events-none absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-primary/15 blur-3xl" />
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.07]"
          style={{ backgroundImage: "radial-gradient(circle at 1px 1px, white 1px, transparent 0)", backgroundSize: "22px 22px" }}
        />

        <div className="relative flex items-center gap-3">
          <BrandMark />
          <span className="text-lg font-semibold tracking-tight">Credit Assist</span>
        </div>

        <div className="relative">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight">
            Credit decisions,
            <br />
            <span className="text-white/70">assisted.</span>
          </h1>
          <p className="mt-4 max-w-sm text-[15px] leading-relaxed text-white/70">
            One workspace for loan origination and review, from the first conversation to the underwriter's desk.
          </p>
          <ul className="mt-10 space-y-5">
            {FEATURES.map(({ Icon, title, text }) => (
              <li key={title} className="flex gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/15">
                  <Icon width={18} height={18} />
                </span>
                <span>
                  <span className="block text-sm font-semibold">{title}</span>
                  <span className="block text-sm text-white/60">{text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-xs uppercase tracking-[0.2em] text-white/50">AI-assisted · Human decides</p>
      </aside>

      {/* ---------- form ---------- */}
      <main className="flex flex-1 items-center justify-center px-5 py-10 sm:px-10">
        <div className="w-full max-w-[420px]">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <BrandMark />
            <span className="text-lg font-semibold text-charcoal">Credit Assist</span>
          </div>

          <h2 className="text-2xl font-semibold tracking-tight text-charcoal">Sign in</h2>
          <p className="mt-1.5 text-sm text-charcoal/60">Choose your workspace and sign in with your staff account.</p>

          <div role="radiogroup" aria-label="Workspace" className="mt-7 grid grid-cols-3 gap-2 rounded-2xl bg-white p-1.5 ring-1 ring-line/70">
            {ROLES.map(({ id, label, hint, Icon }) => {
              const on = role === id;
              return (
                <button
                  key={id}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => {
                    setParams(id === "rm" ? {} : { as: id }, { replace: true });
                    setError("");
                  }}
                  className={
                    "flex flex-col items-start gap-1.5 rounded-xl px-3.5 py-3 text-left transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 " +
                    (on ? "bg-charcoal text-white shadow-md shadow-charcoal/20" : "text-charcoal hover:bg-surface")
                  }
                >
                  <Icon width={18} height={18} className={on ? "text-white" : "text-primary"} />
                  <span className="text-sm font-semibold leading-tight">{label}</span>
                  <span className={"text-xs leading-snug " + (on ? "text-white/65" : "text-charcoal/55")}>{hint}</span>
                </button>
              );
            })}
          </div>

          <form onSubmit={submit} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="username" className="mb-1.5 block text-sm font-medium text-charcoal">
                Username
              </label>
              <div className="relative">
                <UserIcon width={18} height={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-charcoal/40" />
                <input
                  ref={userRef}
                  id="username"
                  name="username"
                  autoComplete="username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className={INPUT}
                  placeholder={ROLES.find((r) => r.id === role)!.placeholder}
                  aria-invalid={!!error || undefined}
                  aria-describedby={message ? "login-message" : undefined}
                />
              </div>
            </div>
            <div>
              <label htmlFor="password" className="mb-1.5 block text-sm font-medium text-charcoal">
                Password
              </label>
              <div className="relative">
                <LockIcon width={18} height={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-charcoal/40" />
                <input
                  id="password"
                  name="password"
                  type={show ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={INPUT + " pr-12"}
                  aria-invalid={!!error || undefined}
                  aria-describedby={message ? "login-message" : undefined}
                />
                <button
                  type="button"
                  onClick={() => setShow((s) => !s)}
                  aria-label={show ? "Hide password" : "Show password"}
                  aria-pressed={show}
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-2 text-charcoal/50 transition hover:text-charcoal focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30"
                >
                  {show ? <EyeOffIcon width={18} height={18} /> : <EyeIcon width={18} height={18} />}
                </button>
              </div>
            </div>

            {message && (
              <p
                id="login-message"
                role="alert"
                className={
                  "rounded-xl px-3.5 py-2.5 text-sm " +
                  (error ? "border border-red-200 bg-red-50 text-red-700" : "border border-primary/25 bg-primary/5 text-deep")
                }
              >
                {message}
              </p>
            )}

            <button
              type="submit"
              disabled={busy}
              aria-busy={busy || undefined}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-4 py-3 text-[15px] font-semibold text-white shadow-lg shadow-primary/25 transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-wait disabled:opacity-70"
            >
              {busy && <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />}
              {busy ? "Signing in..." : `Sign in as ${ROLES.find((r) => r.id === role)!.label}`}
            </button>
          </form>

          <p className="mt-8 text-center text-xs text-charcoal/45">For authorised bank staff only.</p>
        </div>
      </main>
    </div>
  );
}

export function BrandMark({ small = false }: { small?: boolean }) {
  return (
    <span
      aria-hidden
      className={
        "flex shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-deep text-white shadow-md shadow-primary/30 ring-1 ring-white/20 " +
        (small ? "h-9 w-9" : "h-10 w-10")
      }
    >
      <SparkIcon width={small ? 17 : 19} height={small ? 17 : 19} />
    </span>
  );
}
