# Temporal Range

Turns a word, a date or a span of dates into `start|end` in UTC.

| Input (`inputs.string`) | Output (`outputs.string`), run on 2027-01-02 |
|---|---|
| `yesterday` | `2027-01-01T00:00:00Z\|2027-01-01T23:59:59Z` |
| `today` | `2027-01-02T00:00:00Z\|2027-01-02T23:59:59Z` |
| `tomorrow` | `2027-01-03T00:00:00Z\|2027-01-03T23:59:59Z` |
| `2027-03-05` | `2027-03-05T00:00:00Z\|2027-03-05T23:59:59Z` |
| `2027-03-05 to 2027-03-07` | `2027-03-05T00:00:00Z\|2027-03-07T23:59:59Z` |
| `2027-03-05T06:00:00Z\|2027-03-05T18:00:00Z` | the same |
| blank | blank |

Anything else stops the run with a message that lists what is accepted.

**Blank means "no range".** The script doesn't choose one, so the model that
follows applies its own default.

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
