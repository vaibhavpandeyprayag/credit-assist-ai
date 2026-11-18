import { Link } from "react-router-dom";
import LoginForm from "../components/LoginForm";
import { BoltIcon, ShieldCheckIcon, SparkIcon } from "../components/icons";
import type { Session } from "../types";

const BENEFITS = [
  { icon: BoltIcon, title: "Decisions in minutes", text: "Capture, verify and assess loans without the paperwork chase." },
  { icon: SparkIcon, title: "Your AI co-pilot", text: "Documents read, numbers checked and memos drafted for you." },
  { icon: ShieldCheckIcon, title: "You stay in control", text: "AI assists. You make every final call." },
];

export default function RmLogin({ onLogin }: { onLogin: (s: Session) => void }) {
  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      {/* Hero panel */}
      <section className="relative overflow-hidden bg-gradient-to-br from-primary via-primary to-deep px-8 py-10 text-white sm:px-12 lg:py-16">
        <div aria-hidden className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-white/10" />
        <div aria-hidden className="absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-white/10" />
        <div aria-hidden className="absolute bottom-24 right-10 h-24 w-24 rounded-full bg-white/10" />

        <div className="relative mx-auto flex h-full max-w-lg flex-col justify-between gap-10">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-white text-xl font-black text-primary shadow-lg">
              C
            </span>
            <span className="text-xl font-bold tracking-tight">Credit Assist AI</span>
          </div>

          <div>
            <h1 className="text-3xl font-extrabold leading-tight sm:text-4xl lg:text-5xl">
              Faster loans.
              <br />
              Happier customers.
            </h1>
            <p className="mt-4 max-w-md text-base text-white/85 sm:text-lg">
              Everything you need to take a loan from first conversation to sanction, in one place.
            </p>

            <ul className="mt-8 hidden space-y-4 sm:block">
              {BENEFITS.map(({ icon: Icon, title, text }) => (
                <li key={title} className="flex items-start gap-4 rounded-2xl bg-white/10 p-4 backdrop-blur">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/20">
                    <Icon />
                  </span>
                  <div>
                    <p className="font-semibold">{title}</p>
                    <p className="text-sm text-white/80">{text}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>

          <p className="hidden text-sm text-white/70 lg:block">AI-assisted, human decides.</p>
        </div>
      </section>

      {/* Form panel */}
      <section className="flex items-center justify-center bg-surface px-6 py-10">
        <div className="w-full max-w-md rounded-3xl bg-white p-8 shadow-xl shadow-charcoal/10 sm:p-10">
          <span className="inline-block rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-deep">
            Relationship Manager
          </span>
          <h2 className="mt-4 text-3xl font-bold text-charcoal">Welcome back</h2>
          <p className="mb-8 mt-1 text-charcoal/70">Sign in to pick up your cases where you left off.</p>

          <LoginForm portal="rm" variant="rm" onSuccess={onLogin} />

          <p className="mt-8 border-t border-line pt-5 text-center text-sm text-charcoal/70">
            Underwriter or Admin?{" "}
            <Link to="/staff/login" className="font-semibold text-primary hover:text-deep hover:underline">
              Use the staff login
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
