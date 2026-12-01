# Test fixtures

`penguins_small.csv` has 8 hand-made rows, small enough to check every expected value by hand:

| Row | species / island | body_mass_g | What it tests | Expected result |
|---|---|---|---|---|
| 1 | Adelie / Torgersen | 3750 | normal row | kept, 3.75 kg |
| 2 | Adelie / Torgersen | 3800 | normal row | kept, 3.8 kg |
| 3 | Adelie / Torgersen | NA | missing body mass | rejected: `missing body_mass_g` |
| 4 | Gentoo / Biscoe | 5000 | normal row | kept, 5.0 kg |
| 5 | Gentoo / Biscoe | 5000 | exact duplicate of row 4 | removed as a duplicate |
| 6 | Gentoo / Biscoe | 5500 | missing `sex` | kept (sex is not needed) |
| 7 | Chinstrap / Dream | abc | non-numeric body mass | rejected: `non-numeric body_mass_g` |
| 8 | ` chinstrap ` / Dream | 3500 | extra spaces, lowercase | kept, standardized to `Chinstrap` |

`expected_summary.csv` is the summary computed by hand from the 5 kept rows:

- Adelie / Torgersen: (3.75 + 3.8) / 2 = 3.775 kg; flipper (181 + 186) / 2 = 183.5 mm
- Chinstrap / Dream: 3.5 kg; flipper 196 mm
- Gentoo / Biscoe: (5.0 + 5.5) / 2 = 5.25 kg; flipper (211 + 230) / 2 = 220.5 mm
