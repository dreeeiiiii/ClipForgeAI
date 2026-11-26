import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { Button } from "../../components/ui/button";

import { bytes } from "../../lib/format";

export function DiagnosticsPage() {
  const report = useQuery({ queryKey: ["diagnostics"], queryFn: ({ signal }) => api.diagnostics(signal), staleTime: 60_000 });
  if (report.isPending) return <section><h1>System diagnostics</h1><p role="status" className="mt-4 text-muted">Reading hardware and installed tools...</p></section>;
  if (report.isError) return <section><h1>System diagnostics</h1><p role="alert" className="my-4">{report.error.message}</p><Button onClick={() => void report.refetch()}>Retry diagnostics</Button></section>;
  const data = report.data;
  return <section className="max-w-5xl"><div className="mb-8 flex items-center justify-between gap-4"><div><p className="eyebrow">HARDWARE AWARENESS</p><h1>System diagnostics</h1></div><Button variant="outline" disabled={report.isFetching} onClick={() => void report.refetch()}>Refresh report</Button></div>
    <p className="mb-6 text-muted">Captured {new Date(data.captured_at).toLocaleString()}. Recommended profile: {data.recommended_profile}. Recommendations are provisional; one heavy stage runs at a time.</p>
    <div className="grid gap-6 lg:grid-cols-2"><article className="panel"><h2>Processor &amp; memory</h2><p className="mt-4">{data.cpu.model}</p><p className="text-muted">{data.cpu.physical_cores ?? "Unknown"} physical cores / {data.cpu.logical_threads} logical threads</p><dl className="details"><dt>Usable RAM</dt><dd>{bytes(data.memory.total_bytes)}</dd><dt>Available RAM</dt><dd>{bytes(data.memory.available_bytes)}</dd><dt>Commit limit</dt><dd>{bytes(data.memory.commit_limit_bytes)}</dd><dt>Free disk</dt><dd>{bytes(data.storage[0]?.free_bytes)}</dd></dl></article>
    <article className="panel"><h2>Graphics adapters</h2>{data.gpu.length === 0 && <p className="mt-4 text-muted">Adapter details unavailable. GPU capability is unknown.</p>}{data.gpu.map((gpu) => <div key={gpu.name} className="mt-4"><h3 className="font-semibold">{gpu.name}</h3><p className="text-muted">{gpu.memory_kind}</p><dl className="details"><dt>Separate VRAM</dt><dd>{bytes(gpu.dedicated_vram_bytes)}</dd><dt>Shared capacity</dt><dd>{bytes(gpu.shared_memory_bytes)}</dd><dt>Reported allocation</dt><dd>{bytes(gpu.adapter_reported_dedicated_bytes)}</dd></dl><p className="text-sm text-muted">{gpu.note}</p></div>)}</article>
    <article className="panel"><h2>FFmpeg capabilities</h2><p className="mt-4 break-words text-muted">{data.ffmpeg.version ?? "FFmpeg unavailable"}</p><p className="mt-2">libass: {data.ffmpeg.libass ? "Present" : "Not verified"}</p><dl className="details">{Object.entries(data.ffmpeg.encoders).map(([name, state]) => <div key={name} className="contents"><dt>{name}</dt><dd>{state.replaceAll("_", " ")}</dd></div>)}</dl><p className="text-sm text-muted">Listed hardware support does not establish that an encoder works on this machine.</p></article>
    <article className="panel"><h2>Ollama models</h2><p className="mt-4 text-muted">{data.ollama.reachable ? `Service reachable (${data.ollama.version ?? "version unknown"})` : "Service unavailable"}</p>{!data.ollama.models_known ? <p>Installed models unknown.</p> : data.ollama.models.length === 0 ? <p>No installed models reported.</p> : <ul className="mt-4 space-y-3">{data.ollama.models.map((model) => <li key={model.name}><span className="font-semibold">{model.name}</span><span className="ml-2 text-muted">{bytes(model.size_bytes)}{model.default ? " / configured default" : ""}</span></li>)}</ul>}<p className="mt-4 text-sm text-muted">Diagnostics do not load, download or delete models.</p></article></div>
    {data.warnings.length > 0 && <aside className="panel mt-6" aria-label="Diagnostic warnings"><h2>Before processing</h2><ul className="mt-4 list-disc space-y-2 pl-5">{data.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></aside>}
  </section>;
}
