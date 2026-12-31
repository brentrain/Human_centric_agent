# Human Centric Agent v0.1 — local development

Use Python 3.11 or newer. This is a single-user, offline simulation. Use fictional data only. The server has no login and the SQLite file is unencrypted. Keep the server on loopback and run it only on a trusted machine.

## Install and start

From the repository root on macOS or Linux, create an environment if you do not already have one.

```sh
python3 -m venv .venv
```

Install the dependencies and run the tests.

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
```

Start the API and stop it with Ctrl+C.

```sh
.venv/bin/python -m uvicorn hca.api:app --host 127.0.0.1 --port 8000
```

The server creates `hca.sqlite3` in the current directory on startup. Tests use separate temporary files. The OpenAPI schema is available at http://127.0.0.1:8000/openapi.json. Interactive documentation that loads external assets is disabled.

## Try a simulated grocery request

Use a second terminal. The sample basket costs 655 cents. Inspect the lines, total, action ID, and revision in the response.

```sh
curl -sS http://127.0.0.1:8000/objectives -H 'Content-Type: application/json' -d '{"objective":"Buy apples, bread and milk"}'
```

Replace the placeholders below with the returned `action.id` and `action.revision`. Approval alone leaves the action pending execution. To decline or revoke before execution, use the reject route instead.

```sh
curl -sS -X POST http://127.0.0.1:8000/actions/ACTION_ID/approve -H 'Content-Type: application/json' -d '{"revision":"REVISION"}'
curl -sS -X POST http://127.0.0.1:8000/actions/ACTION_ID/execute
curl -sS http://127.0.0.1:8000/activity
```

The simulator returns a fictional receipt. Repeating execution for a completed action returns the saved result. A new objective creates a separate proposal with its own approval. A rejected, unapproved, executing, or uncertain action returns HTTP 409 on execution. A timeout can return a plan with status `uncertain`, so inspect the result even on HTTP 200. An interrupted process may leave `executing` in storage. Both states block further execution. There is no automatic reconciliation in v0.1.

## API reference

| Method and path | Purpose |
| --- | --- |
| POST /objectives | Submit an objective and get a structured plan. |
| GET /plans | List saved plans. |
| GET /plans/{plan_id} | Read tasks, dependencies, priorities, and action state. |
| POST /actions/{action_id}/approve | Approve the reviewed revision. |
| POST /actions/{action_id}/reject | Decline or revoke an unused approval. |
| POST /actions/{action_id}/execute | Run the authorized simulation once. |
| GET /preferences | Read local preferences. |
| PUT /preferences/{key} | Create or replace a string value, e.g. `{"value":"oats, bread"}`. |
| DELETE /preferences/{key} | Delete a preference. Existing plans retain their original snapshots. |
| GET /activity?limit=100 | Read recent events, newest first. Maximum 500 per request. |

The mock provider matches English grocery keywords and recognizes apples, bananas, bread, milk, and oats. Each mention represents one unit. A generic grocery request uses the `grocery_items` preference or defaults to an apple and oats. Other requests return a generic manual plan. Review every proposal. The mock does not understand negation, quantities, or dietary constraints.

## Boundaries

The provider supplies draft tasks and item names. The backend validates dependencies, prices the basket, and creates a separate action. The permission engine checks the stored approval against the exact action and basket, then consumes it in a SQLite transaction before dispatch. Only the local simulator is included. No real accounts, payments, or external AI services are involved.

The API assumes a trusted local caller. A revision identifies the reviewed proposal and does not authenticate a person. The activity history records state transitions and sanitized errors. Plans and preferences remain on disk until removed. There is no account management, plan deletion, or retention schedule in this version.
