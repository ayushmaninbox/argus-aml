import Header from "@/components/header";
import AgentRail from "@/components/agent-rail";
import KpiStrip from "@/components/kpi-strip";
import ResultsTabs from "@/components/results-tabs";

export default function Home() {
  return (
    <div className="flex min-h-dvh flex-col bg-[#F7F7F8] lg:h-dvh lg:overflow-hidden">
      <Header />

      {/* app frame: agent rail + results workspace; rail and main scroll independently on desktop */}
      <div className="grid flex-1 lg:min-h-0 lg:grid-cols-[340px_1fr]">
        <AgentRail />

        <main className="flex flex-col gap-4 px-4 py-4 sm:px-5 lg:min-h-0 lg:overflow-y-auto">
          <KpiStrip />
          <ResultsTabs />
        </main>
      </div>
    </div>
  );
}
