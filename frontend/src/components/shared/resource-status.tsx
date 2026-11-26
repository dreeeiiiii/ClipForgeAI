import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { bytes } from "../../lib/format";

export function ResourceStatus() {
  const query = useQuery({ queryKey: ["resources"], queryFn: ({ signal }) => api.resources(signal), refetchInterval: 5000, refetchIntervalInBackground: false });
  if (query.isPending) return <span role="status">Reading system resources...</span>;
  if (query.isError) return <span role="status">System resources unavailable. Check Diagnostics before processing.</span>;
  const data = query.data;
  const models = !data.ollama.residency_known ? "unknown" : data.ollama.resident_models.map((model) => model.name).join(", ") || "none resident";
  return <div role="status" className="flex flex-wrap gap-x-6 gap-y-1"><span>Available RAM {bytes(data.memory.available_bytes)}</span><span>Free disk {bytes(data.storage[0]?.free_bytes)}</span><span>Queue {data.queued_jobs}</span><span>Models: {models}</span></div>;
}
