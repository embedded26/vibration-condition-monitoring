# Security Considerations

| Threat | Mitigation |
|---|---|
| Unauthorised data submission or tampering | API key on all data routes, constant-time comparison |
| Oversized payloads (DoS) | `MAX_WINDOW_SAMPLES` limit, pydantic validation; set proxy body-size limit (e.g. 2 MB) |
| Malformed numeric input (NaN/Inf) | Rejected before processing |
| Information leakage | Generic 500 responses; details only in logs |
| Secrets in source | `.env` git-ignored, generated with random values |
| Container escape impact | Non-root user, slim base image |
| Vulnerable dependencies | Dependabot for pip, actions and Docker |

## Production checklist

- [ ] TLS at the reverse proxy; restrict source IPs to sensor gateways where possible.
- [ ] Long random `API_KEY`; separate keys per gateway if you extend `require_api_key`.
- [ ] Database not exposed outside the compose network.
- [ ] Request body limit at the proxy.
- [ ] Backups encrypted at rest.

Diagnostic results support maintenance decisions but are not safety functions; machine
protection must remain with dedicated protection systems.
