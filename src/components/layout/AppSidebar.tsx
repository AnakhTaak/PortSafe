import { motion } from "framer-motion";
import {
  Anchor,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  CloudSun,
  FileText,
  LayoutDashboard,
  Radio,
  Settings,
} from "lucide-react";
import portsafeSymbol from "../../assets/portsafe-symbol.svg";
import type { ConnectionMode, DashboardPage } from "../../types/vessel";

type Props = {
  activePage: DashboardPage;
  collapsed: boolean;
  connectionMode: ConnectionMode;
  onCollapse: () => void;
  onNavigate: (page: DashboardPage) => void;
};

const navigation: Array<{
  label: DashboardPage;
  icon: typeof LayoutDashboard;
}> = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Live Traffic", icon: Radio },
  { label: "Port Operations", icon: Anchor },
  { label: "Analytics", icon: BarChart3 },
  { label: "Weather", icon: CloudSun },
  { label: "Reports", icon: FileText },
  { label: "Settings", icon: Settings },
];

export function AppSidebar({
  activePage,
  collapsed,
  connectionMode,
  onCollapse,
  onNavigate,
}: Props) {
  return (
    <motion.aside
      className={`sidebar ${collapsed ? "sidebar--collapsed" : ""}`}
      animate={{ width: collapsed ? 68 : 224 }}
      transition={{ duration: 0.22, ease: "easeInOut" }}
    >
      <div className="brand-row">
        <div className="brand-mark" aria-hidden="true">
          <img src={portsafeSymbol} alt="" />
        </div>
        {!collapsed && (
          <div className="brand-wordmark">
            <span>PORT<span className="brand-accent">SAFE</span></span>
            <small>MARITIME INTELLIGENCE</small>
          </div>
        )}
      </div>

      <div className="nav-section-label">{!collapsed && "WORKSPACE"}</div>
      <nav className="side-nav" aria-label="Main navigation">
        {navigation.map(({ label, icon: Icon }) => (
          <button
            className={`nav-item ${activePage === label ? "nav-item--active" : ""}`}
            key={label}
            type="button"
            title={collapsed ? label : undefined}
            aria-label={label}
            aria-current={activePage === label ? "page" : undefined}
            onClick={() => onNavigate(label)}
          >
            <Icon size={18} strokeWidth={1.8} />
            {!collapsed && <span>{label}</span>}
            {!collapsed && activePage === label && <span className="nav-active-mark" />}
          </button>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <div className={`system-status system-status--${connectionMode}`}>
          <span className="status-dot" />
          {!collapsed && (
            <span>
              <strong>
                {connectionMode === "offline"
                  ? "Offline demo active"
                  : connectionMode === "connecting"
                    ? "Connecting to API"
                  : connectionMode === "streaming"
                    ? "Live simulation stream"
                    : "API fallback active"}
              </strong>
              <small>SIMULATED DATA</small>
            </span>
          )}
        </div>
        <button
          className="collapse-button"
          type="button"
          onClick={onCollapse}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          {!collapsed && <span>Collapse menu</span>}
        </button>
      </div>
    </motion.aside>
  );
}
