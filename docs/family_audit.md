# Audit of the Dutch model-family rules

Done 2026-12-03, before publication. **The AI assistant that wrote the rules also did this
audit. It is not an independent human review**, and "inspected" below never means that a
second person checked a name.

The 97.5% "coverage" figure is the share of registrations that a written rule assigns to a
family. It is **not** a measured accuracy rate, and this audit does not produce one for the
whole mapping.

## Method

Rebuild with `scripts/09_family_audit.py` (needs the local register data). Names are
selected with the rules as they stood before the audit
(`configs/nl_model_families_pre_audit.toml`), from make and name pairs with 10 or more cars:

| Selection | What it covers |
|---|---|
| Largest 40 families | Their names with 100 or more cars |
| Largest 100 merged names | Names filed under a family with a different name |
| Alias rules | Every alias match |
| Pattern rules | Matches with 100 or more cars (BMW, Mercedes-Benz, Lexus designations) |
| Electric and combustion | Names with 100 or more cars in families that have both |
| Random mapped sample | 100 of the 376 mapped names with 10 to 99 cars (seed 20261203) |
| Unmatched | Every name without a rule with 200 or more cars, and 60 random smaller ones |
| Other brand in the name | Cross-manufacturer collision risk |
| Length conflict | Names whose median vehicle length is 18 cm or more from their family's |
| Reading the full list | Further names noticed while reading all rule-matched names |

Each selected name was judged from the name, the assigned family and the count, with
vehicle length and powertrain from the register where the case was doubtful. Manufacturer
information was looked up for one case: that the Mazda2 Hybrid is a Toyota-built car sold
alongside the Mazda2 (press coverage, for example
[Carscoops](https://www.carscoops.com/2021/12/2022-mazda2-hybrid-is-a-rebadged-toyota-yaris-for-europe/)).
The other corrections rest on general knowledge of the model ranges and on the name itself.

Verdicts are in `configs/family_audit_verdicts.csv`. The review table, one row per
inspected name, is [`nl_family_audit.csv`](../reports/tables/nl_family_audit.csv). All names
with 10 or more cars, inspected or not, are in
[`nl_family_mapping.csv`](../reports/tables/nl_family_mapping.csv).

## How far the audit reaches

| Status | Names | Cars | Share of cars |
|---|---|---|---|
| Inspected by the assistant | 534 | 1,684,440 | 68.5% |
| Matched by rule, not inspected | 616 | 753,116 | 30.6% |
| No rule, keeps its own name, not inspected | 373 | 13,547 | 0.6% |
| Unresolved | 7 | 1,319 | 0.1% |
| Names with under 10 cars, not listed | 2,032 | 5,471 | 0.2% |

In the random sample of 100 smaller mapped names: 96 accepted, 1 error, 2 unresolved,
1 ambiguous. That describes names in that size range, not cars.

## Errors corrected

Rule fixed before the price-share checks were rerun: correct a confirmed error when it
involves 50 or more cars.

| Names | Cars | Was | Now |
|---|---|---|---|
| Mazda2 Hybrid | 3,012 | Mazda2 (a different car) | Mazda2 Hybrid |
| Jaecoo7 PHEV | 246 | Apart from Jaecoo7 | Jaecoo7 |
| MINI "JCW Countryman", "JCW Aceman" | 152 | Body unknown | Countryman, Aceman |
| Audi RS 3, RS 5, RS 6 spelled with a space | 130 | Separate names | RS3, RS5, RS6 |
| Audi SQ6 body variants | 134 | Separate names | SQ6 |
| Toyota Prius+ | 135 | Prius | Prius+ |
| Peugeot E-Rifter | 99 | Apart from Rifter | Rifter |
| Citroën C4 Picasso | 92 | C4 | C4 Picasso |

In total 4,000 cars, 0.16% of the register data used. A rule for "RS 4" was added with the
other Audi spellings.

## Confirmed errors left in place (under 50 cars each)

Opel Zafira Life grouped with the unrelated Zafira Tourer (18 cars); "Cee D" apart from
Ceed (25); "Omoda5 EV" apart from Omoda5 (33); DS "N 8" also spelled "NO 8" (25);
"E-Combo Life" apart from Combo (19). Three more involve fewer than 10 cars: a "Cooper
Countryman" filed under the hatch, a Transit Connect under Transit, and a "500 Abarth"
under the 500.

## Ambiguous, left as they are

* **Renamed cars stay apart:** Volvo XC40 (electric) and EX40, C40 and EC40; Audi e-tron
  and Q8 e-tron; DS 4 and N°4.
* **One name, unrelated cars:** Ford Explorer and Renault Scenic. Powertrain keeps them in
  separate analysis cells.
* **Broad families:** BMW 2 Series mixes coupé and MPV bodies; Mercedes-Benz EQE names do
  not say saloon or SUV.
* **Two nameplates in one string:** "Vivaro Zafira Life" (458 cars), "Expert Traveller"
  (117), "Jumpy Spacetourer" (511), "3008 5008" (12), filed under the first.
* **Brand attribution:** some Abarth and Cupra cars are registered under Fiat and Seat.

## Unresolved

MINI John Cooper Works cars whose name gives no body (823 cars) are kept in their own
group. Body variants of makes without rules stay apart (for example Smart EQ Fortwo coupé
and cabrio). Many motorhome names are converter codes rather than nameplates.

## Effect on results

| | Before | After |
|---|---|---|
| Families | 2,627 | 2,622 |
| Main price-share coefficient (95% interval) | −0.571 (−1.093, −0.049) | −0.600 (−1.150, −0.050) |
| Checks failed | S3, S4 | S3, S4 |
| Verdict | sensitive to specification | sensitive to specification |
| Top-25 families per year | | unchanged |
| Family concentration (HHI) 2025 | 93.4 | 93.4 |

The earlier tables are in `reports/tables/pre_audit/`. This is recorded as protocol
deviation 7.
