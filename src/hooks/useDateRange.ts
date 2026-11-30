import { useState } from "react";

function getTodayUtc(): string {
  return new Date().toISOString().slice(0, 10);
}

function getThirtyDayStart(today: string): string {
  const date = new Date(`${today}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() - 29);
  return date.toISOString().slice(0, 10);
}

export function useDateRange() {
  const [endDate, setEndDate] = useState(getTodayUtc);
  const [startDate, setStartDate] = useState(() => getThirtyDayStart(getTodayUtc()));

  return {
    startDate,
    endDate,
    setStartDate,
    setEndDate,
    today: getTodayUtc(),
    invalid: startDate > endDate || endDate > getTodayUtc(),
  };
}
