import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";

export function HealthStatus() {
  const health = useQuery({ queryKey: ["health"], queryFn: ({ signal }) => api.health(signal) });
  return <span role="status">{health.isPending ? "Checking API..." : health.isError ? "API unavailable - check local startup" : `API ${health.data.status} / database ${health.data.database}`}</span>;
}
