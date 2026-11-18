import ApplicationsTable from "../../components/application/ApplicationsTable";
import { useSession } from "../../components/layout/AppShell";
import { CheckCircleIcon, ClockIcon, FolderIcon, PlusIcon, SparkIcon } from "../../components/icons";
import LinkButton from "../../components/ui/LinkButton";
import PageHeader from "../../components/ui/PageHeader";
import StatCard from "../../components/ui/StatCard";
import { RM_CHAT_PATH } from "../../config/chat";
import { rmApplicationPath } from "../../config/rmNav";
import { useApplications } from "../../hooks/useApplications";

/** RM home: counts of the RM's own applications, then the list of what they submitted. */
export default function Dashboard() {
  const session = useSession();
  const firstName = session.name.split(" ")[0];
  const { load, data, refresh } = useApplications(); // the API returns only this RM's applications

  const c = data?.counts;
  const stats = [
    { label: "Total applications", value: c?.total ?? "-", hint: c ? `${c.today} submitted today` : undefined, icon: FolderIcon },
    { label: "Pending with Underwriter", value: c?.awaiting_review ?? "-", hint: "Submitted, awaiting review", icon: ClockIcon },
    { label: "Applications approved", value: c?.approved ?? "-", hint: "Approved by the underwriter", icon: CheckCircleIcon },
  ];

  return (
    <>
      <PageHeader
        title={`Hello, ${firstName}`}
        subtitle="Here is where your applications stand."
        action={
          <div className="flex flex-wrap gap-3">
            <LinkButton to={RM_CHAT_PATH} variant="ai">
              <SparkIcon /> Chat with AI
            </LinkButton>
            <LinkButton to="/rm/applications/new">
              <PlusIcon /> New Application
            </LinkButton>
          </div>
        }
      />

      <section aria-label="Application counts" className="grid gap-4 sm:grid-cols-3">
        {stats.map((s) => (
          <StatCard key={s.label} {...s} />
        ))}
      </section>

      <ApplicationsTable
        title="My applications"
        load={load}
        onRefresh={() => refresh()}
        linkTo={rmApplicationPath}
        emptyText="You have not submitted any applications yet. Start one with New Application."
      />
    </>
  );
}
