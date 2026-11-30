import { ChevronDown, MapPin } from "lucide-react";
import type { Port } from "../../types/vessel";

type Props = {
  ports: Port[];
  selectedPort: Port;
  onChange: (portId: string) => void;
};

export function PortSelector({ ports, selectedPort, onChange }: Props) {
  return (
    <label className="port-select-wrap">
      <MapPin size={15} aria-hidden="true" />
      <select
        className="port-select"
        aria-label="Select port"
        value={selectedPort.id}
        disabled={ports.length === 0}
        onChange={(event) => onChange(event.target.value)}
      >
        {ports.map((port) => (
          <option value={port.id} key={port.id}>{port.name}</option>
        ))}
      </select>
      <ChevronDown size={14} className="port-select-chevron" aria-hidden="true" />
    </label>
  );
}
