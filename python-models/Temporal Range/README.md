# Temporal Range

Turns a word, a date, a span of dates or a duration into `start|end` in UTC.

| Input (`inputs.string`) | Output (`outputs.string`), run on 2027-01-02 at 09:00 UTC |
|---|---|
| `yesterday` | `2027-01-01T00:00:00Z\|2027-01-01T23:59:59Z` |
| `today` | `2027-01-02T00:00:00Z\|2027-01-02T23:59:59Z` |
| `tomorrow` | `2027-01-03T00:00:00Z\|2027-01-03T23:59:59Z` |
| `2027-03-05` | `2027-03-05T00:00:00Z\|2027-03-05T23:59:59Z` |
| `2027-03-05 to 2027-03-07` | `2027-03-05T00:00:00Z\|2027-03-07T23:59:59Z` |
| `2027-03-05T06:00:00Z\|2027-03-05T18:00:00Z` | the same |
| `PT6H` | `2027-01-02T09:00:00Z\|2027-01-02T15:00:00Z` |
| `-PT30M` | `2027-01-02T08:30:00Z\|2027-01-02T09:00:00Z` |
| `P3D` | `2027-01-02T09:00:00Z\|2027-01-05T09:00:00Z` |
| blank | the same as `today` |

Anything else stops the run with a message that lists what is accepted.

**Durations** are ISO 8601 with one number and one unit: `PT6H` (hours),
`PT30M` (minutes) or `P3D` (days), counted from now. A minus sign looks back.
For anything finer, give `start|end`.

**Blank means today**, so there is always a range. A workflow with its own
default should use this model only when a range has been given.

**Length is not limited.** A model with a maximum applies it itself.

## Use it in brew

Add a Python Script functional, load [temporal_range.py](temporal_range.py),
connect a String to `inputs.string`, and connect `outputs.string` to whatever
needs the range.

## Test

From this folder:

```bash
python -m pytest tests
```
