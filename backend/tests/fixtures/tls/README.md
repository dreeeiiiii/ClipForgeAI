These public test fixtures are a self-signed certificate and its intentionally
published private key for local TLS tests only. They are not application secrets
and must never be used outside tests. The certificate covers `youtube.com` and
`youtu.be`; tests trust it only in an injected client SSL context. No certificate
is installed in the operating system trust store.
