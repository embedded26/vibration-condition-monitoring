# Testing Strategy

Signal-processing code is only trustworthy if it is checked against inputs whose correct
answer is known. The tests therefore build synthetic waveforms analytically.

| File | Level | Examples |
|---|---|---|
| `test_signal.py` | Unit | 3 mm/s tone at 50 Hz → 3.00 mm/s; tone at 5 Hz excluded from band; sine crest factor √2 and kurtosis 1.5; 1x/2x/3x amplitudes within 3-5 %; bearing frequencies for a 6205-type bearing; envelope detection of outer-race impacts; invalid inputs |
| `test_rules.py` | Unit | ISO zone boundaries, unbalance, misalignment, zone D, bearing fault, baseline/one-sided anomaly, health index ordering, trend projection |
| `test_api.py` | Integration | Auth, validation, CRUD, bearing endpoint, automatic baseline after 10 readings, growing unbalance → ANOMALY + UNBALANCE + positive trend, bearing fault via API, finding filters and ack |

```bash
./entry.sh test     # coverage + JUnit in reports/
./entry.sh lint
```

## Detection quality check

During development, 40 healthy waveforms (different noise seeds) produced **0** false
findings, and 20 weak outer-race faults (0.5 g impacts) were **all** detected. Repeat this
check when changing thresholds.

## End-to-end

`./entry.sh up && ./entry.sh demo`: pump-01 must end in zone D with UNBALANCE, fan-02 with
BEARING_OUTER_RACE, motor-03 healthy.

## Simulated equipment

CI also sends 30 days of simulated readings to the running service. It expects the unbalance of the pump and the
bearing fault of the fan to be found, and no fault on the healthy motor.

## PostgreSQL

The suite uses SQLite by default. CI also runs it on PostgreSQL 16, the deployed database,
and checks that the migrations match the models. To do the same locally, point
`TEST_DATABASE_URL` at an empty throwaway database, because the tests drop every table:

```bash
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/scratch ./entry.sh test
```
