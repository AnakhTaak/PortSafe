import type { Vessel } from "../types/vessel";

export function searchVessels(vessels: Vessel[], query: string): Vessel[] {
  const normalized = query.trim().toLowerCase();
  if (!normalized) return [];

  return vessels.filter((vessel) =>
    [vessel.name, vessel.id, vessel.type, vessel.destination]
      .some((value) => value.toLowerCase().includes(normalized)),
  );
}
