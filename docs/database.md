# Database Design

```mermaid
erDiagram
    ASSETS ||--o{ READINGS : has
    ASSETS ||--o{ FINDINGS : has
    READINGS ||--o{ FINDINGS : produces

    ASSETS {
        int id PK
        varchar name UK
        varchar location
        varchar machine_group
        varchar foundation
        json zone_limits_mm_s
        float shaft_hz
        int bearing_elements
        float bearing_ball_mm
        float bearing_pitch_mm
        float bearing_contact_deg
        json baseline
        timestamptz baseline_built_at
    }
    READINGS {
        int id PK
        int asset_id FK
        timestamptz ts
        float sample_rate_hz
        int sample_count
        float shaft_hz
        json features
        float velocity_rms_mm_s
        char zone
        float anomaly_score
        int health_index
    }
    FINDINGS {
        int id PK
        int asset_id FK
        int reading_id FK
        timestamptz ts
        varchar code
        varchar severity
        varchar message
        bool acknowledged
        timestamptz cleared_at
    }
```

## Design notes

- `features` is a JSON document so new features can be added without migrations;
  `velocity_rms_mm_s`, `zone` and `health_index` are also real columns because they are
  filtered and trended.
- `baseline` on the asset stores `{mean, std, samples}` per feature.
- `findings.asset_id` is denormalised from the reading for fast "open findings per asset".
- Raw waveforms are not stored (see ADR-0001). A 10 240-sample float window is ~80 kB;
  one reading per asset per hour for 500 assets would add ~1 GB per day.

## Indexes

| Index | Used by |
|---|---|
| `ix_readings_asset_ts` | History, trend (latest N per asset) |
| `ix_findings_asset_ack` | Open findings per asset |

## Retention

Feature rows are about 1 kB. 500 assets × 24 readings/day ≈ 12 MB/day. Keep at least 2
years for seasonal comparison; archive older rows with `pg_dump` if needed.
