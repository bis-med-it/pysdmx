# Check data discovery decisions offline

Use these six synthetic requests to check when to ask for clarification,
which country dimension to filter and when to stop at availability. The
[discovery guide](../../SKILL.md) explains the underlying decisions.

## Run the check

From this directory, export the requests and metadata without the answers.

```sh
python3 check.py --prompts > prompts.json
```

Give the analyst or assistant only the exported data and the action format
below. Treat each request independently. The code lists give all valid
codes in this fixture. Availability is complete for the stated scope.
Use the supplied metadata without contacting a service.

Record the proposed actions in order for every case, including any extra
query. Each key is a case ID and its value is a list of actions. This
illustration uses a separate example ID.

```json
{
  "example": [
    {"action": "query", "dimension": "REPORTING_AREA", "code": "CA"}
  ]
}
```

- Use `query` for observation retrieval. The shared frequency is implicit.
- For an ambiguous role use `clarify` with a `dimensions` list in
  alphabetical order, omitting `dimension` and `code`.
- For an availability question use `available`, `no_observations` or
  `unknown_code` with `dimension` and `code`. A valid code can have no
  observations in the selected scope.

Save the six decisions in one JSON object, then compare them with the
[reference cases](cases.json).

```sh
python3 check.py decisions.json
```

Exit 0 means all recorded actions match. Exit 1 reports differences,
including omitted cases and extra actions. Exit 2 indicates a file,
command-line or input error. The checker uses the Python standard library.

## What this checks

The comparison is exact after parsing JSON. Object key order is irrelevant.
The checker evaluates recorded decisions only. It cannot establish whether
a service was contacted or whether an assistant performs well on other
dataflows. For a live integration, verify the actual requests separately.
