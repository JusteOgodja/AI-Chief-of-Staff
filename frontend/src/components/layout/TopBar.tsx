import { NavLink } from "react-router-dom";
import { IS_PUBLIC_DEMO } from "@/lib/api";

const destinations = [
  { to: "/", label: "Overview", text: "Overview" },
  { to: "/review", label: "Try & review", text: "Experiment" },
  { to: "/agent", label: "Ask the workspace", text: "Ask archive" },
  { to: "/graph", label: "Knowledge graph", text: "Knowledge graph" },
  { to: "/changes", label: "Decision timeline", text: "Timeline" },
  { to: "/conflicts", label: "Risk signals", text: "Risk signals" },
];

export default function TopBar() {
  return (
    <header className="research-topbar">
      <div className="research-shell research-navigation">
        <NavLink to="/" aria-label="AI Chief of Staff home" className="research-brand">
          <span className="research-symbol" aria-hidden="true">A<span>CS</span></span>
          <span>AI Chief of Staff<small>{IS_PUBLIC_DEMO ? "Decision intelligence research lab" : "Decision intelligence workspace"}</small></span>
        </NavLink>
        <nav aria-label="Primary navigation" className="research-nav">
          {destinations.map(item => (
            <NavLink key={item.to} to={item.to} end={item.to === "/"} aria-label={item.label}
              className={({ isActive }) => isActive ? "research-nav-link active" : "research-nav-link"}>
              {item.text}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  );
}
