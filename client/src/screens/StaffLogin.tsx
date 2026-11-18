import { Link } from "react-router-dom";
import LoginForm from "../components/LoginForm";
import type { Session } from "../types";

export default function StaffLogin({ onLogin }: { onLogin: (s: Session) => void }) {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md overflow-hidden rounded-lg border border-line bg-white shadow-sm">
        <header className="bg-charcoal px-6 py-5 text-white">
          <h1 className="text-xl font-bold">Credit Assist AI</h1>
          <p className="mt-0.5 text-sm text-line">Underwriter and Admin sign in</p>
        </header>
        <p className="bg-primary px-6 py-2 text-center text-sm font-medium text-white" role="note">
          AI-assisted, human decides
        </p>

        <div className="px-6 py-6">
          <LoginForm portal="staff" variant="staff" onSuccess={onLogin} />
          <p className="mt-6 text-center text-sm text-charcoal/70">
            Relationship Manager?{" "}
            <Link to="/rm/login" className="font-semibold text-primary hover:text-deep hover:underline">
              Use the RM login
            </Link>
          </p>
        </div>
      </div>
    </main>
  );
}
