# E018 CQ Warehouse evidence

Backend: cq_warehouse 0.8.0 (git gumyr/cq_warehouse @ a57bb7a24762d367d66369f280a24c38a64e73dd, Apache-2.0),
CadQuery 2.8.0, `cad` profile, worker `mechforge/workers/cq_components.py`, task `components`.

Hardware for the E015 5 mm shafts: deep-groove bearing 625 (table "SKT", 5x16x5 mm), socket head
cap screw M5x16 (table iso4762), hex nut M5 (table iso4032).

Result: `checks_failed`, one failure kept as found.

- All table dimensions match the generated solids within 1e-4 mm (bore, outer diameter, width;
  head diameter, head height, length; across flats, height, hole).
- Bearing designation 625 follows the ISO 15 bore-code rule (bore 5 mm) and equals the 5 mm shaft.
- **Failed:** the bearing solid does not survive STEP export. The generated bearing is one solid
  with a single shell holding both rings and the 12 balls; OpenCASCADE reports it valid before
  export, but the re-imported solid is invalid and its volume is 7.7 % larger (733.9 vs 681.3 mm^3).
  The screw and nut round-trip within 1e-13. Until this is fixed upstream or worked around, the
  bearing STEP from cq_warehouse must not be used as a CAD deliverable.
- Modelled bearing mass at 7850 kg/m^3 is 5.35 g against a table mass of 5 g (reported only).

Load ratings, fatigue load limit, reference and limiting speeds present in the cq_warehouse
table are not carried into the component record (raw worker output only), because the table does
not identify its source document or edition. Rating and life calculations need the manufacturer's
catalogue.
