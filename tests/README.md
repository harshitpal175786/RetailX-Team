# Shared acceptance test

Use only tests/sample in a disposable schema. All people, identifiers and transactions here are synthetic. Keep these files separate from the actual data. The following are target assertions for the modules the team will write.

| Owner | Expected result |
|---|---|
| M1 | Discover 9 files and 12 data records. A replay adds no facts. |
| M2 | Four sales rows become two accepted, one rejected for zero quantity and one identical duplicate quarantined. The blank customer maps to key 0. |
| M3 | One event survives. Device OS is Android and context source is test-app. |
| M4 | Two sales total 280.00. The first uses Sports and nets 180.00. At midnight on 16 October, Electronics has list price 120.00, but the sale nets 100.00. Signed inventory change is +7. |
| M5 | Athena returns two sales and 280.00. A deliberate wrong expected count of three blocks approval in a separate test run. Restore the correct expectation and retry. |

For the incident test, add a column in a separate disposable copy. Check that the changed file is held, all of its rows are accounted for and the previous committed totals remain unchanged.
