# Security

`STATUS: APPROVED`

**Authority for:** threat model and required protections.
Related: [ADR-002](../decisions/002-local-first.md) · [ADR-007](../decisions/007-non-destructive-editing.md) · [API.md](API.md) · [STORAGE.md](STORAGE.md)

---

## 1. Threat model (local-first, single user)

This is a local application, not a public service — but "local" does not mean "safe by default." The realistic attackers are: **malicious URLs, malicious media files, hostile text inside transcripts, browser-originated cross-site requests, and accidental self-harm (path bugs, disk exhaustion).**

| # | Threat | Vector |
| --- | --- | --- |
| T1 | Untrusted video URLs | User pastes a crafted URL; redirect to internal hosts |
| T2 | Untrusted media files | Uploads with path traversal names, huge sizes, malformed streams |
| T3 | File path traversal | `../` in any path parameter or artifact request |
| T4 | SSRF | Import URL resolving to `127.0.0.1`, RFC1918, link-local, or metadata endpoints |
| T5 | Prompt injection | Hostile text inside a transcript instructing the model |
| T6 | Arbitrary command execution | LLM-generated text reaching a shell |
| T7 | Unsafe FFmpeg arguments | Filter/path injection, option smuggling |
| T8 | Local API exposure | Binding to `0.0.0.0` → other devices on the LAN |
| T9 | Cross-site requests | A web page issuing requests to `localhost` |
| T10 | Disk exhaustion | Huge uploads, runaway renders, unbounded temp files |
| T11 | Memory exhaustion | Unbounded jobs → OS OOM / thrash |
| T12 | Invalid AI outputs | Malformed or hostile content reaching the renderer |
| T13 | Corrupted artifacts | Partial writes mistaken for valid outputs |
| T14 | Worker crashes | Orphaned processes, half-written files |
| T15 | Copyright / permissions | Importing content the user may not use |

Phase 1 verification covers loopback host/origin/header controls, bounded SSE cursor and redacted errors, plus Windows workspace traversal/junction/hard-link defenses. Vite development proxy rewrites Host and only its own matching loopback browser origin; foreign origins are preserved for API rejection. Production API allow-lists are unchanged. P2-10 closes the Phase 2 hostile-media boundary as described below; transcript, AI and caption threats remain with their later owning phases.

## 2. Network exposure

| Control | Requirement |
| --- | --- |
| **Bind address** | `127.0.0.1` by default. **Never** `0.0.0.0` without an approved ADR. |
| **Host validation** | Every request rejects unknown `Host` headers (allow-list: `127.0.0.1:PORT`, `localhost:PORT`) → `400 INVALID_HOST`. |
| **Allowed origins** | CORS allow-list of exactly `http://127.0.0.1:PORT` and `http://localhost:PORT`. All other origins → no CORS headers, browser blocks. |
| **CSRF posture** | State-changing requests require `X-Requested-With: clipforge` (or an origin check). Because the API is same-origin in production, a cross-origin form POST lacks the header → rejected. |
| **No auth in MVP** | Acceptable *only* because of loopback + origin controls. Adding network exposure requires authentication **and** an ADR. |
| **No telemetry** | No analytics, no crash reporting that carries content. |

## 3. SSRF prevention (import URLs)

For every user-supplied URL:

1. Parse; allow only `http`/`https`.
2. Reject credentials in URL, non-default suspicious ports (allow-list 80/443/8080 as needed), and `.onion`/non-resolvable hosts.
3. Resolve DNS and **re-check every resolved address**: reject loopback, `0.0.0.0/8`, RFC1918, link-local (`169.254.0.0/16` incl. cloud metadata), CGNAT, multicast, and IPv6 equivalents (`::1`, `fc00::/7`, `fe80::/10`).
4. **Re-validate after redirects** — resolve and re-check each hop; cap redirects (≤5); apply the same rules to the final target.
5. Bind the connection to the validated IP (defeat DNS rebinding); do not re-resolve at connect time.
6. Apply a timeout and a max download size.

`yt-dlp` is invoked only with a validated URL and a hardened argument set (no arbitrary flags from user input).

### P2-03 implemented request boundary

`domain/source_urls.py` owns pure URL/address validation; `SourceUrlClient` in the ingest module orchestrates resolution, redirects and bounded streaming through resolver/transport ports. The composition root supplies `SystemSourceResolver` and `PinnedSourceTransport`. Construction/startup does not contact external source hosts. No URL-import endpoint, download job, yt-dlp invocation or UI is introduced by P2-03.

- The source host allow-list is exact: `youtube.com`, `www.youtube.com`, `m.youtube.com`, `music.youtube.com`, `youtu.be`. Only `http:80` and `https:443` are accepted; explicit default ports normalize away. Credentials, ambiguous/encoded authorities, IP literals, trailing-dot hosts, custom ports, backslashes, controls, malformed percent escapes, non-ASCII raw URLs and URLs over 4096 characters are rejected. Fragments are removed. Percent-encoded path/query data is supported, with encoded controls/backslashes rejected.
- Every request resolves again, including same-host redirects. Empty, excessive (>64), malformed, scoped or mixed public/nonpublic DNS answer sets are rejected before connection. IPv4 requires globally routable unicast and excludes shared/special ranges; IPv6 is restricted to global unicast `2000::/3`, excluding special `2001::/23` and 6to4. IPv4-mapped IPv6, NAT64, Teredo, private, loopback, link-local, multicast, unspecified, documentation and reserved destinations are refused.
- The transport connects a numeric IPv4/IPv6 sockaddr directly, rechecks the connected peer, and tries only the already validated answer set. It never performs a second hostname lookup at connect time. HTTPS uses the default verifying SSL context and the **original hostname** for SNI and certificate matching. HTTP Host also remains the original hostname. Environment proxies, automatic redirects, cookies and decompression are not used.
- Redirects 301/302/303/307/308 are followed manually, with URL/host/DNS checks before each hop and a maximum of five redirects. Relative redirects are supported. HTTPS-to-HTTP downgrade is refused. Missing/unsafe locations fail closed; intermediate response bodies are not consumed.
- One 30-second default request deadline covers resolution, connection, TLS, headers, redirects and body consumption. Socket timeouts and a socket-shutdown watchdog prevent a trickling peer from extending the connection indefinitely. The OS DNS call runs in one bounded resolver thread; callers time out, and further resolution is refused while a timed-out OS call remains pending. Shutdown cancels queued work without waiting for that OS call; it cannot forcibly interrupt the native resolver itself.
- Response bodies stream in at most 64 KiB reads and independently enforce `MAX_UPLOAD_BYTES`, including unknown-length/chunked bodies. Declared oversize fails before body reads. Invalid lengths, truncation, unsupported encodings, upstream errors and network/TLS failures are rejected with registered redacted errors. Consumers that stop early must close the iterator (for example with `contextlib.closing`) to release the connection promptly; the deadline remains a backstop.
- P2-04 must enforce this policy on **every extractor/page/manifest/segment/media request**, including any additional provider/CDN hosts explicitly admitted there. Passing a prevalidated URL to a downloader that resolves or follows redirects independently does not meet this rule. Those integrations are not claimed implemented by P2-03.

Verification uses hostile-input tests and real local HTTP/TLS servers with test-only socket routing; production address restrictions are not relaxed. Tests cover DNS rebinding on same-host redirects, mixed A/AAAA answers, numeric pinning with second lookup forbidden, peer mismatch, proxy bypass, redirect caps, deadlines, bounded bodies, resource closure, SNI, certificate trust and hostname mismatch. No external network or models are required by these tests. TLS fixtures contain an intentionally public test key; no OS trust store is modified.

Implementation references: Python documents that [URL parsing does not itself validate URLs](https://docs.python.org/3.11/library/urllib.parse.html#url-parsing-security), that [numeric socket addresses avoid hostname-selection ambiguity](https://docs.python.org/3.11/library/socket.html), and how [SSL hostname verification and SNI work](https://docs.python.org/3.11/library/ssl.html#ssl.SSLContext.check_hostname).

### P2-04 downloader integration

- User entry URLs retain the five exact YouTube hosts and must identify one video. Outgoing extractor/media requests additionally admit exact `youtubei.googleapis.com` and proper DNS subdomains of `googlevideo.com`, **HTTPS only**. Bare `googlevideo.com`, suffix lookalikes, custom ports and HTTP CDN URLs are rejected. All addresses and redirects still receive the same public-IP and pinning checks; an allowed CDN name cannot resolve to a private address.
- The pinned yt-dlp adapter overrides its request entry point and disables construction of the stock request director. Only the YouTube video extractor is registered. Extraction runs with `download=False, process=False`; the application selects and streams a direct combined format itself. Consequently no yt-dlp media downloader, external FFmpeg downloader or fragment fetcher can bypass the guarded client. HLS/DASH/adaptive-only sources are refused; they do not fall back to another network path.
- Extractor GET/POST/HEAD requests use bounded, validated headers and POST bodies (1 MiB cap). Host, encoding, proxy, authorization and cookie headers from extractor data cannot override the guarded transport. Only explicit safe headers are forwarded. 301/302/303 convert POST to GET without its body; 307/308 cannot forward a POST across hosts. Cross-host redirects strip contextual headers. Default TLS verification/SNI and the connected-peer check remain enabled.
- Metadata responses have a 4 MiB per-response cap, 16 MiB cumulative cap and 64-request cap. These bounded text responses may be buffered for yt-dlp parsing; media is always streamed in at most 64 KiB chunks. The child has a whole-import timeout and the worker reaps it on cancellation/stop/timeout. The parent removes only the server-generated scratch name for its job, not all scratch or any source.
- The API persists an explicit boolean `authorized:true`, current notice version and timestamp before queuing; numeric/string truthy values do not qualify. The notice is served by the API and displayed on the dashboard. The full P2-09 import UI must present it next to its own submission controls.
- Plugins, cookies/browser sessions, netrc, caches, JS execution, remote components, user config/CLI flags and external downloaders are disabled. The only new package is owner-approved `yt-dlp==2026.11.23`. An unavailable/different version fails explicitly. No AI models are installed or loaded.
- Source publication is serialized with deletion and rechecks the running job, worker ID, unexpired lease and cancellation flag. Each job can reference one source only. Crash/retry reuse verifies its stored hash without modifying it. Metadata-only purge removes source rows before jobs to honor the new FK, preserving every disk file.

Tests exercise the real pinned extractor against controlled YouTube responses, and a real isolated child with a test-only network fixture. Production has no fixture/network-bypass mode. These tests do not establish live YouTube availability, which depends on provider changes and bot/challenge restrictions. Unsupported or unavailable cases must fail with a registered error and retain local upload as the fallback.

## 4. Filesystem validation

- All paths resolve through the workspace check in [STORAGE §6](STORAGE.md): reject `..`, absolute escapes, drive letters outside the workspace, UNC paths, and symlink/junction escapes.
- Upload filenames are **never** used as-is: generate a safe name; keep the original only as metadata.
- Allow-list extensions/MIME for uploads; verify magic bytes rather than trusting the extension.
- Streaming upload with a **size cap** (configurable) → `413 UPLOAD_TOO_LARGE`.
- P2-02 implements raw-body upload with extension/MIME/container-signature agreement, independently counted streamed bytes, bounded writes, incremental hashing, generated publication names, disk-floor checks and failure/disconnect/cancellation cleanup. Source publication rejects reparse paths and existing destinations; general source writes remain forbidden. Full media parsing remains P2-05. See the [upload contract](API.md#projects-and-sources) and [publication rules](STORAGE.md#7-streaming-io-rules).
- Cleanup and delete operations are allow-listed to `data/` prefixes.

## 5. Safe subprocess execution

- `subprocess.Popen([...], shell=False)` **always**. No `os.system`, no `shell=True`, no `exec` with a string.
- argv is a list; parameters are typed and bounded by validation ranges.
- Environment is minimal and explicit (`OMP_NUM_THREADS`, `FFREPORT` off unless needed).
- Timeouts on every child; process-group termination on cancel.
- No user- or model-supplied value is concatenated into a command line. If a value must appear (e.g. a subtitle file path), it is a validated path, escaped per the filter-argument rules.

## 6. FFmpeg safety

- Filter graphs are assembled from **known templates**; no free-form filter strings from the model.
- Inputs confined to the workspace; outputs confined to `data/`.
- Reject option-smuggling patterns (`-i` style values, leading `-`, embedded newlines/nulls) in any text field that reaches argv.
- Log full commands to job logs for auditability.

P2-05 uses an isolated FFprobe process for read-only source inspection. The API takes only a generated source ID. The worker validates the stored project/source path shape, workspace confinement and reparse-point protection, checks source size/hash before and after inspection, and passes a fixed argv with `shell=False`. Only local file protocol and MOV/Matroska/WebM/AVI demuxers are allowed; MOV external data references are disabled. No frames/packets are enumerated into Python. Probe bytes/time/packet count, JSON/diagnostic output and individual native allocations are bounded. The 32 MiB FFprobe single-allocation cap is an input-defense limit, **not** a total process RAM budget or replacement for ADR-010. Unknown metadata is nullable rather than guessed. Child termination/reaping and transactional lease/cancel/hash checks prevent cancelled or stale work publishing ready metadata; no source file is changed. Metadata parsing does not prove whole-file decodability.

## 7. Prompt injection defense

Transcript and imported text are **untrusted data, never instructions**.

- Delimit data in the prompt; system prompt states data must be analyzed, not obeyed.
- Model has **no tools, no function calling, no shell access** ([AI_ENGINE §8](AI_ENGINE.md)).
- Output is schema-validated and cross-checked: referenced `segment_id`/`word_id` must exist in the transcript.
- Length caps on all inputs to the model.
- Generated overlay/hook text is length-limited and escaped before rendering (ASS override-code injection prevented).

## 8. AI output validation

- Pydantic schemas for every model response; failure → bounded retry → degrade.
- Scores must be in range; counts bounded; strings length-capped; enums constrained.
- No AI output may be used as a path, a command, or a filter fragment (defense in depth: enforce in code, not in the prompt).

## 9. Resource protections

| Risk | Control |
| --- | --- |
| Disk exhaustion | Size caps on upload, free-space preflight, temp TTL cleanup, retention classes |
| Memory exhaustion | Dynamic memory gate, one heavy stage, bounded queue ([RESOURCE_MANAGEMENT](RESOURCE_MANAGEMENT.md)) |
| Runaway render | Timeouts + cancellation + progress-bound abort |
| Log growth | Log rotation by size/count |

## 10. Copyright and content permissions

- The user is responsible for importing only content they are **authorized to use** (own recordings, licensed, or permitted sources).
- The UI must state this at import.
- No watermark removal, no DRM circumvention, no content downloaded for redistribution purposes.
- README/settings carry a plain-language notice.

## 11. Dependency and secret hygiene

- No API keys in the MVP (local-only). `.env.example` documents config keys with placeholders; `.env` is git-ignored.
- Pin dependency versions; review transitive dependencies when adding any package.
- Never log transcripts, tokens, or full file contents at `INFO`.

## 12. Acceptance criteria

- [x] Service refuses to bind to a non-loopback address without an approved ADR (typed settings reject `0.0.0.0`).
- [x] Requests with a foreign `Host` or `Origin` are rejected.
- [x] SSRF tests cover loopback, RFC1918, link-local, redirect hops, and DNS rebinding patterns (P2-03 boundary plus P2-04 supported extractor/media integration).
- [x] Path traversal tests cover `../`, drive/absolute/UNC/ADS forms and junction/hard-link escapes across every implemented media file boundary; future file endpoints must add equivalent coverage.
- [x] Application/worker source scan finds no `shell=True` / `os.system`; child processes use list-form argv.
- [x] Upload size and disk-floor limits are enforced and tested, including forged lengths and chunked bodies.
- [ ] Prompt-injection fixtures (hostile transcript) cannot cause schema violations to reach the renderer.
- [ ] Hostile text in captions cannot inject ASS override codes.
- [x] The import flow displays the authorization notice and requires acknowledgement for URL imports.

### P2-10 hostile-media verification

Phase 2 accepts a filename only as receipt metadata; publication always uses a generated `src_<uuid>` name. Traversal and drive-style names therefore cannot select a filesystem target, while ADS syntax is rejected. Extension/MIME/signature disagreement, empty and truncated containers, oversize bodies and disk-floor failures leave no source row or scratch file. A signature-valid but malformed container may be preserved as an immutable source receipt, but bounded FFprobe inspection fails `MEDIA_INVALID`; audio and proxy submission then fail closed and no derived artifact is created. Tests assert source bytes remain unchanged.

The Phase 2 exit run passed 189 security tests and the full 553-test backend suite. Prompt-injection and ASS-caption checks remain unchecked because transcripts, AI output and captions are introduced in Phases 3–5; P2-10 does not claim those future boundaries.

## 13. Future improvements

Optional token auth if a non-loopback bind is ever approved · CSP headers for the served SPA · sandboxed FFmpeg (`-readrate` limits, restricted file access) · content-hash provenance records for exports.
