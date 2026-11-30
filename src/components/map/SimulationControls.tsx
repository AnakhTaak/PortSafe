import { useEffect, useState } from "react";
import { Clock3, History, Pause, Play, RotateCcw, Radio, X } from "lucide-react";
import { portsafeApi } from "../../services/portsafeApi";
import type { ObservationFrame, SimulationStatus } from "../../types/vessel";

type Props = {
  portId: string;
  status: SimulationStatus | null;
  busy: boolean;
  error: string | null;
  lastUpdated: string | null;
  onSimulationAction: (action: "start" | "pause" | "reset") => void;
  onPlaybackChange: (frame: ObservationFrame | null) => void;
};

function formatTime(value: string | null): string {
  if (!value) return "Waiting for first update";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Update time unavailable"
    : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function SimulationControls({
  portId,
  status,
  busy,
  error,
  lastUpdated,
  onSimulationAction,
  onPlaybackChange,
}: Props) {
  const [expanded, setExpanded] = useState(false);
  const [frames, setFrames] = useState<ObservationFrame[]>([]);
  const [playbackIndex, setPlaybackIndex] = useState<number | null>(null);
  const [playbackRunning, setPlaybackRunning] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState(1);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyLoaded, setHistoryLoaded] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  useEffect(() => {
    setFrames([]);
    setPlaybackIndex(null);
    setPlaybackRunning(false);
    setHistoryLoaded(false);
    setHistoryLoading(false);
    setHistoryError(null);
    onPlaybackChange(null);
  }, [onPlaybackChange, portId]);

  useEffect(() => {
    if (!playbackRunning || playbackIndex === null || frames.length < 2) return;
    const timer = window.setInterval(() => {
      setPlaybackIndex((current) => {
        if (current === null || current >= frames.length - 1) {
          setPlaybackRunning(false);
          return frames.length - 1;
        }
        return current + 1;
      });
    }, 1_000 / playbackSpeed);
    return () => window.clearInterval(timer);
  }, [frames.length, playbackIndex, playbackRunning, playbackSpeed]);

  useEffect(() => {
    onPlaybackChange(
      playbackIndex === null ? null : frames[playbackIndex] ?? null,
    );
  }, [frames, onPlaybackChange, playbackIndex]);

  useEffect(() => {
    if (!expanded || playbackIndex !== null) return;
    let active = true;
    const refreshHistory = async () => {
      if (!historyLoaded) setHistoryLoading(true);
      setHistoryError(null);
      try {
        const history = await portsafeApi.getVesselHistory(portId);
        if (active) {
          setFrames(history);
          setHistoryLoaded(true);
        }
      } catch (requestError) {
        if (active) {
          setHistoryError(
            requestError instanceof Error
              ? requestError.message
              : "Could not load simulated playback history.",
          );
        }
      } finally {
        if (active) setHistoryLoading(false);
      }
    };
    void refreshHistory();
    const timer = window.setInterval(() => {
      void refreshHistory();
    }, 5_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [expanded, historyLoaded, playbackIndex, portId]);

  const selectFrame = (index: number) => {
    setPlaybackRunning(false);
    setPlaybackIndex(index);
  };

  const returnToCurrent = () => {
    setPlaybackRunning(false);
    setPlaybackIndex(null);
  };

  const simulationAvailable = status?.available === true;
  const displayedTime = playbackIndex === null
    ? lastUpdated
    : frames[playbackIndex]?.recordedAt ?? null;

  return (
    <div className="simulation-controls">
      <div className="simulation-control-actions">
        <button
          className="simulation-quick-button"
          type="button"
          disabled={!simulationAvailable || busy}
          aria-label={status?.running ? "Pause simulation" : "Start simulation"}
          title={
            simulationAvailable
              ? status?.running ? "Pause simulation" : "Start simulation"
              : "Dynamic simulation controls require database mode"
          }
          onClick={() => onSimulationAction(status?.running ? "pause" : "start")}
        >
          {status?.running ? <Pause size={13} /> : <Play size={13} />}
          <span>{status?.running ? "RUNNING" : "PAUSED"}</span>
        </button>
        <button
          className={`simulation-history-toggle ${expanded ? "is-expanded" : ""}`}
          type="button"
          aria-expanded={expanded}
          aria-label={expanded ? "Close simulation playback controls" : "Open simulation playback controls"}
          onClick={() => {
            if (expanded) {
              returnToCurrent();
              setExpanded(false);
            }
            else setExpanded(true);
          }}
        >
          {expanded ? <X size={14} /> : <History size={14} />}
          <span>{expanded ? "Close" : "Playback"}</span>
        </button>
      </div>

      {expanded && (
        <section className="simulation-control-panel" aria-label="Simulation and playback controls">
          <div className="simulation-control-heading">
            <span><Radio size={13} /> SIMULATION CONTROLS</span>
            <small>{status?.available ? "DYNAMIC" : "RECORDED DEMO"}</small>
          </div>
          <div className="simulation-control-status">
            <span className={`simulation-control-dot ${status?.running ? "is-running" : ""}`} />
            <span>{status?.running ? "Simulation running" : "Simulation paused"}</span>
            <time>{formatTime(displayedTime)}</time>
          </div>
          <div className="simulation-control-buttons">
            <button
              type="button"
              disabled={!simulationAvailable || busy}
              onClick={() => onSimulationAction(status?.running ? "pause" : "start")}
            >
              {status?.running ? <Pause size={13} /> : <Play size={13} />}
              {status?.running ? "Pause" : "Resume"}
            </button>
            <button
              type="button"
              disabled={!simulationAvailable || busy}
              onClick={() => onSimulationAction("reset")}
            >
              <RotateCcw size={13} />
              Reset simulation
            </button>
          </div>
          <div className="playback-heading">
            <span><Clock3 size={13} /> RECORDED PLAYBACK</span>
            {historyLoading && <span className="playback-loading">LOADING</span>}
          </div>
          {historyError || error ? (
            <p className="playback-error" role="status">{historyError ?? error}</p>
          ) : null}
          {frames.length > 0 ? (
            <>
              <div className="playback-controls">
                <button
                  type="button"
                  aria-label={playbackRunning ? "Pause playback" : "Play history"}
                  disabled={frames.length < 2}
                  onClick={() => {
                    setPlaybackIndex((current) =>
                      current === null || current >= frames.length - 1 ? 0 : current,
                    );
                    setPlaybackRunning((running) => !running);
                  }}
                >
                  {playbackRunning ? <Pause size={13} /> : <Play size={13} />}
                </button>
                <input
                  type="range"
                  min={0}
                  max={frames.length - 1}
                  value={playbackIndex ?? frames.length - 1}
                  aria-label="Navigate playback timeline"
                  onChange={(event) => selectFrame(Number(event.target.value))}
                  disabled={frames.length < 2}
                />
                <select
                  aria-label="Playback speed"
                  value={playbackSpeed}
                  onChange={(event) => setPlaybackSpeed(Number(event.target.value))}
                >
                  {[0.5, 1, 2, 4].map((speed) => (
                    <option key={speed} value={speed}>{speed}×</option>
                  ))}
                </select>
              </div>
              <div className="playback-foot">
                <span>{playbackIndex === null ? "LIVE" : formatTime(frames[playbackIndex]?.recordedAt ?? null)}</span>
                <button
                  type="button"
                  onClick={returnToCurrent}
                  disabled={playbackIndex === null}
                >
                  Return to current
                </button>
              </div>
            </>
          ) : (
            !historyLoading && !historyError && (
              <p className="playback-empty">
                {historyLoaded
                  ? `No recorded observations for ${portId}.`
                  : "Open playback to load recorded observations."}
              </p>
            )
          )}
          {status?.lastError && (
            <p className="playback-error" role="status">{status.lastError}</p>
          )}
        </section>
      )}
    </div>
  );
}
