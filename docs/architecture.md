# System Architecture (High-Level Design)

## Context

```mermaid
flowchart LR
    S1[Wireless / wired<br/>vibration sensors] --> GW[Sensor gateway<br/>or edge device]
    GW -- "HTTPS POST waveform" --> API
    subgraph CM["Condition monitoring service (this project)"]
        API[REST API] --> AN[Analysis pipeline]
        AN --> DB[(PostgreSQL)]
    end
    API --> UI[Dashboards / CMMS]
    API --> PL[Maintenance planners]
```

The service is sensor-agnostic: anything that can send an acceleration waveform and its
sample rate over HTTP can use it.

## Containers

```mermaid
flowchart TB
    subgraph compose
        api["api<br/>FastAPI + NumPy"]
        db[("db<br/>PostgreSQL 16")]
        sim["sensor-sim<br/>(profile: demo)"]
    end
    sim -- "POST /readings" --> api
    api -- SQL --> db
```

## Analysis pipeline

```mermaid
flowchart LR
    W[Waveform g, fs] --> V{Validate}
    V --> TD[Time domain<br/>RMS, peak, crest, kurtosis]
    V --> FD[FFT<br/>velocity RMS 10-1000 Hz<br/>1x 2x 3x orders]
    V --> ENV[Envelope analysis<br/>band-pass, Hilbert, spectrum]
    BG[Bearing geometry] --> BF[BPFO / BPFI] --> ENV
    TD --> F[Feature set]
    FD --> F
    ENV --> F
    F --> ISO[ISO 10816-3 zone]
    F --> RULES[Fault rules]
    F --> BASE[Baseline z-score]
    ISO --> HI[Health index]
    BASE --> HI
    RULES --> FIND[Findings]
    BASE --> FIND
    F --> STORE[(Reading)]
    FIND --> STORE
```

## Request sequence

```mermaid
sequenceDiagram
    participant G as Sensor gateway
    participant A as API
    participant S as AnalysisService
    participant D as Database
    G->>A: POST /api/v1/assets/{id}/readings
    A->>A: validate body (pydantic)
    A->>S: analyze(asset, samples, fs)
    S->>S: extract_features + diagnose
    S->>D: load baseline (asset)
    S->>D: INSERT reading + findings
    alt no baseline and N readings reached
        S->>D: UPDATE asset.baseline
    end
    A-->>G: 201 reading with features, zone, health, findings
```

## Key decisions

- Features, not raw data, are stored ([ADR-0001](adr/0001-store-features-not-waveforms.md)).
- Transparent rule-based diagnosis aligned with standard practice ([ADR-0002](adr/0002-rule-based-diagnosis.md)).
- Statistical baseline before machine learning ([ADR-0003](adr/0003-statistical-baseline-before-ml.md)).
- Analysis runs synchronously in the request: a 1 s window at 10 kHz takes a few
  milliseconds, so no queue is needed at this scale. For very large fleets the
  `AnalysisService` can be moved behind a queue without API changes.

## Health status logic

| Status | Condition |
|---|---|
| `no_data` | No readings yet |
| `alarm` | Latest zone D or any open critical finding |
| `watch` | Latest zone C or any open finding |
| `ok` | Otherwise |
