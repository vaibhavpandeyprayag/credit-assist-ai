import ApplicationsTable from "../../components/application/ApplicationsTable";
import { useSession } from "../../components/layout/AppShell";
import { CheckCircleIcon, ClockIcon, FolderIcon, ShieldCheckIcon } from "../../components/icons";
import PageHeader from "../../components/ui/PageHeader";
import StatCard from "../../components/ui/StatCard";
import { staffApplicationPath } from "../../config/staffNav";
import { useApplications } from "../../hooks/useApplications";

/** Underwriter home: application counts, then the submitted applications, newest first. */
export default function StaffDashboard() {
  const session = useSession();
  const { load, data, refresh } = useApplications();

  const c = data?.counts;
  const stats = [
    { label: "Total applications", value: c?.total ?? "-", hint: c ? `${c.today} submitted today` : undefined, icon: FolderIcon },
    { label: "Awaiting review", value: c?.awaiting_review ?? "-", hint: "Submitted, not yet reviewed", icon: ClockIcon },
    { label: "Eligible", value: c?.eligible ?? "-", hint: "All policy checks passed", icon: CheckCircleIcon },
    { label: "Refer", value: c?.refer ?? "-", hint: "Checks need underwriter review", icon: ShieldCheckIcon },
  ];

  return (
    <>
      <PageHeader title={`Hello, ${session.name.split(" ")[0]}`} subtitle="Applications submitted by Relationship Managers for review." />
      <section aria-label="Application counts" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((s) => (
          <StatCard key={s.label} {...s} />
        ))}
      </section>
      <ApplicationsTable
        title="Applications"
        load={load}
        onRefresh={() => refresh()}
        linkTo={staffApplicationPath}
        showSubmittedBy
        emptyText="No applications have been submitted yet."
      />
    </>
  );
}
