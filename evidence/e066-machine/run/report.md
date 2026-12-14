# Requirements-to-Machine

**Outcome** `verified`

| Stage | Status | Reason | Evidence |
|---|---|---|---|
| input | `verified` | Recognized schema and SI fields. Original request retained. | [Open](request.json) |
| synthesis | `verified` | Bounded enumeration, mass ranking and refined native checks passed. | [Open](01-synthesis/result.json) |
| package | `verified` | STEP re-import and BOM-to-graph identity and mass checks passed. | [Open](bom.json) |
| chrono_case_1 | `verified` | comparison_passed | [Open](02-chrono/result.json) |
| chrono_case_2 | `verified` | comparison_passed | [Open](03-chrono/result.json) |

## Scope

- V1 covers a single centered slider-crank or yoke, optionally driven through ideal ratio stages.
- The analytical and independent dynamics checks use prescribed speed, ideal joints and sampled loads.
- STEP contains mass proxies on illustrative axial layers. It supplies geometry and mass properties, without fit, contact, hardware ratings, or physical acceptance evidence.
