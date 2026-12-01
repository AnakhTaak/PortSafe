export type DataMode = "simulation" | "official";

export type OfficialAvailability =
  | "available"
  | "partial"
  | "stale"
  | "unavailable";

export type ProviderState = OfficialAvailability | "not_checked";

export type OfficialProviderStatus = {
  providerId: string;
  name: string;
  status: ProviderState;
  lastCheckedAt: string | null;
  lastSuccessAt: string | null;
  dataUpdatedAt: string | null;
  ageSeconds: number | null;
  message: string | null;
  attribution: string;
  sourceUrl: string;
  simulated: false;
};

export type OfficialDataEnvelope<T> = {
  data: T;
  dataMode: "official";
  providerStatus: OfficialProviderStatus[];
  generatedAt: string;
  simulated: false;
};

export type CurrentWeather = {
  stationName: string;
  stationCode: string | null;
  distanceKm: number | null;
  observedAt: string;
  condition: string | null;
  temperatureC: number | null;
  windSpeedKmh: number | null;
  windDirection: string | null;
  windBearingDegrees: number | null;
  windGustKmh: number | null;
  pressureKpa: number | null;
  humidityPercent: number | null;
};

export type WeatherForecastPeriod = {
  period: string;
  summary: string | null;
  temperatureHighC: number | null;
  temperatureLowC: number | null;
  wind: string | null;
  precipitation: string | null;
};

export type MarineWindForecast = {
  areaName: string;
  period: string | null;
  forecast: string;
};

export type MarineWarning = {
  areaName: string;
  name: string;
  status: string;
};

export type MarineForecast = {
  areaName: string;
  issuedAt: string | null;
  wind: MarineWindForecast[];
  waveSummary: string | null;
  waveIssuedAt: string | null;
  warnings: MarineWarning[];
};

export type OfficialWeatherData = {
  portId: string;
  availability: OfficialAvailability;
  retrievedAt: string;
  latestObservationAt: string | null;
  current: CurrentWeather | null;
  forecast: WeatherForecastPeriod[];
  marine: MarineForecast | null;
  message: string | null;
  attribution: string;
  sourceUrl: string;
  simulated: false;
};

export type WaterLevelPoint = {
  eventAt: string;
  valueMetres: number;
  qualityFlag: string | null;
  reviewed: boolean | null;
};

export type OfficialTideData = {
  portId: string;
  availability: OfficialAvailability;
  stationName: string;
  stationCode: string;
  stationId: string;
  rangeDays: number;
  retrievedAt: string;
  latestObservationAt: string | null;
  observations: WaterLevelPoint[];
  predictions: WaterLevelPoint[];
  highLowPredictions: WaterLevelPoint[];
  message: string | null;
  attribution: string;
  sourceUrl: string;
  units: "m";
  simulated: false;
};

export type AggregateTrafficData = {
  portId: string;
  availability: OfficialAvailability;
  retrievedAt: string;
  latestObservationAt: string | null;
  commercialVessels: number | null;
  cargoVessels: number | null;
  tankerVessels: number | null;
  passengerVessels: number | null;
  otherCommercialVessels: number | null;
  underwayVessels: number | null;
  anchoredOrMooredVessels: number | null;
  congestionIndicator: number | null;
  message: string | null;
  attribution: string;
  sourceUrl: string;
  note: string;
  simulated: false;
};
