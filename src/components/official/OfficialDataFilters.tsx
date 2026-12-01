import type { Port } from "../../types/vessel";

export function OfficialDataFilters({
  ports,
  selectedPortId,
  onPortChange,
  note,
}: {
  ports: Port[];
  selectedPortId: string;
  onPortChange: (portId: string) => void;
  note: string;
}) {
  return (
    <div className="analytics-filters official-data-filters" aria-label="Official data filters">
      <label className="analytics-filter">
        <span>Port</span>
        <select
          value={selectedPortId}
          aria-label="Official data port"
          onChange={(event) => onPortChange(event.target.value)}
        >
          {ports.map((port) => (
            <option key={port.id} value={port.id}>{port.name}</option>
          ))}
        </select>
      </label>
      <span className="official-filter-note">{note}</span>
      <span className="official-mode-badge"><span /> OFFICIAL PUBLIC DATA</span>
    </div>
  );
}
