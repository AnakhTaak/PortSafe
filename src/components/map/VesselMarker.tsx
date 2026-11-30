import { vesselColors } from "../../data/vessels";
import type { Vessel } from "../../types/vessel";

type VesselMarkerElement = {
  element: HTMLDivElement;
  setSelected: (selected: boolean) => void;
  update: (vessel: Vessel) => void;
};

export function createVesselMarker(
  vessel: Vessel,
  onSelect: () => void,
): VesselMarkerElement {
  const element = document.createElement("div");
  element.className = "vessel-marker";

  const button = document.createElement("button");
  button.className = "vessel-marker-button";
  button.type = "button";
  button.setAttribute("aria-expanded", "false");

  const direction = document.createElement("span");
  direction.className = "vessel-direction";
  direction.setAttribute("aria-hidden", "true");

  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("width", "18");
  icon.setAttribute("height", "18");
  icon.setAttribute("fill", "currentColor");
  icon.setAttribute("stroke", "currentColor");
  icon.setAttribute("stroke-width", "1.5");
  const shape = document.createElementNS("http://www.w3.org/2000/svg", "path");
  shape.setAttribute("d", "M3 11 21 3l-8 18-2-8-8-2Z");
  icon.append(shape);
  direction.append(icon);
  button.append(direction);

  const tooltip = document.createElement("div");
  tooltip.className = "vessel-tooltip";
  tooltip.setAttribute("role", "status");
  tooltip.hidden = true;

  const eyebrow = document.createElement("span");
  eyebrow.className = "tooltip-eyebrow";
  const name = document.createElement("strong");
  name.className = "tooltip-vessel-name";

  const route = document.createElement("div");
  route.className = "tooltip-route";
  const speed = document.createElement("span");
  const separator = document.createElement("i");
  const destination = document.createElement("span");
  route.append(speed, separator, destination);

  const arrival = document.createElement("div");
  arrival.className = "tooltip-arrival";
  const arrivalLabel = document.createElement("span");
  arrivalLabel.textContent = "EST. ARRIVAL";
  const arrivalTime = document.createElement("strong");
  arrival.append(arrivalLabel, arrivalTime);
  tooltip.append(eyebrow, name, route, arrival);
  element.append(button, tooltip);

  const update = (updatedVessel: Vessel) => {
    button.setAttribute(
      "aria-label",
      `${updatedVessel.name}, ${updatedVessel.type} vessel. Focus for details.`,
    );
    direction.style.color = vesselColors[updatedVessel.type];
    direction.style.setProperty("--heading", `${updatedVessel.heading}deg`);
    eyebrow.textContent =
      `${updatedVessel.type.toUpperCase()} · ${updatedVessel.status.toUpperCase()}`;
    name.textContent = updatedVessel.name;
    speed.textContent = `${updatedVessel.speedKnots.toFixed(1)} kn`;
    destination.textContent = `To ${updatedVessel.destination}`;
    arrivalTime.textContent = updatedVessel.estimatedArrival;
  };
  update(vessel);

  let hovered = false;
  let focused = false;
  let selected = false;
  const updateVisibility = () => {
    const visible = hovered || focused || selected;
    tooltip.hidden = !visible;
    button.setAttribute("aria-expanded", String(visible));
    element.classList.toggle("vessel-marker--active", visible);
  };

  element.addEventListener("mouseenter", () => {
    hovered = true;
    updateVisibility();
  });
  element.addEventListener("mouseleave", () => {
    hovered = false;
    updateVisibility();
  });
  button.addEventListener("focus", () => {
    focused = true;
    updateVisibility();
  });
  button.addEventListener("blur", () => {
    focused = false;
    updateVisibility();
  });
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    onSelect();
  });

  return {
    element,
    setSelected: (value) => {
      selected = value;
      updateVisibility();
    },
    update,
  };
}
