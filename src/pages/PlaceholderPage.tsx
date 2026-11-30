import { motion } from "framer-motion";
import { ArrowUpRight, Construction } from "lucide-react";
import type { DashboardPage } from "../types/vessel";

type Props = {
  page: Exclude<DashboardPage, "Overview">;
};

const pageDescriptions: Record<Props["page"], string> = {
  "Live Traffic": "Explore simulated vessel movements and port traffic patterns.",
  "Port Operations": "A dedicated workspace for port calls, berth activity and turnaround operations.",
  Analytics: "Operational insights and historical trends will be available here.",
  Weather: "Local marine conditions and forecast tools will be available here.",
  Reports: "Build and export port activity reports from this workspace.",
  Settings: "Manage dashboard preferences and workspace configuration.",
};

export function PlaceholderPage({ page }: Props) {
  return (
    <motion.section
      className="placeholder-page"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      aria-labelledby="placeholder-title"
    >
      <div className="placeholder-content">
        <span className="placeholder-icon"><Construction size={19} /></span>
        <span className="placeholder-eyebrow">PORTSAFE WORKSPACE</span>
        <h1 id="placeholder-title">{page}</h1>
        <p>{pageDescriptions[page]}</p>
        <span className="placeholder-status">COMING IN A FUTURE PHASE <ArrowUpRight size={13} /></span>
      </div>
    </motion.section>
  );
}
