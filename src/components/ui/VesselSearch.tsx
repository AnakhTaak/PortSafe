import { useMemo, useRef, useState } from "react";
import { Search, Ship, X } from "lucide-react";
import { searchVessels } from "../../services/vesselService";
import type { Vessel } from "../../types/vessel";

type Props = {
  focusedVesselId: string | null;
  vessels: Vessel[];
  onSelect: (id: string) => void;
};

export function VesselSearch({ focusedVesselId, vessels, onSelect }: Props) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const results = useMemo(() => {
    return searchVessels(vessels, query).slice(0, 5);
  }, [query, vessels]);

  const choose = (id: string) => {
    onSelect(id);
    setOpen(false);
    setQuery("");
    inputRef.current?.blur();
  };

  return (
    <div className="search-wrap">
      <Search size={16} className="search-icon" aria-hidden="true" />
      <input
        ref={inputRef}
        className="global-search"
        type="search"
        value={query}
        placeholder="Search vessels, destinations..."
        aria-label="Search simulated vessels"
        aria-expanded={open && results.length > 0}
        aria-controls="vessel-search-results"
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => query && setOpen(true)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && results[0]) choose(results[0].id);
          if (event.key === "Escape") setOpen(false);
        }}
      />
      {query && (
        <button
          className="search-clear"
          type="button"
          aria-label="Clear vessel search"
          onClick={() => {
            setQuery("");
            setOpen(false);
          }}
        >
          <X size={14} />
        </button>
      )}
      {open && query.trim() && (
        <div className="search-results" id="vessel-search-results" role="listbox">
          {results.length ? results.map((vessel) => (
            <button
              className={`search-result ${focusedVesselId === vessel.id ? "search-result--selected" : ""}`}
              type="button"
              role="option"
              aria-selected={focusedVesselId === vessel.id}
              key={vessel.id}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(vessel.id)}
            >
              <span className="search-result-icon"><Ship size={15} /></span>
              <span className="search-result-copy">
                <strong>{vessel.name}</strong>
                <small>{vessel.type} · {vessel.destination}</small>
              </span>
              <span className="search-result-id">{vessel.id}</span>
            </button>
          )) : (
            <div className="search-empty">No simulated vessels found</div>
          )}
        </div>
      )}
    </div>
  );
}
