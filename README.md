# Termux IoT Server

Turn an Android phone or laptop into a small local sensor collector. Uses Python 3.10+ and SQLite with no pip dependencies. A separate dashboard is optional.

## Start

In Termux install Python and curl with `pkg install python curl`. In the project directory run the following in a shell.

```sh
export IOT_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))')"
export IOT_ORIGIN=http://127.0.0.1:8000
python server.py &
collector=$!
```

The server binds to loopback by default. For a gateway on your isolated test Wi-Fi, set `export IOT_HOST=0.0.0.0` **before** startup. Use the phone's Wi-Fi IP in the gateway and dashboard. IOT_ORIGIN is the exact address of the dashboard page. Keep the token private. Generating a new token requires updating all clients.

## Send a reading and check storage

```sh
url=http://127.0.0.1:8080/api/readings
curl -H "Authorization: Bearer $IOT_TOKEN" -H "Content-Type: application/json" \
  -d '{"device":"node-7","metrics":{"temperature_c":-1.25,"humidity_pct":50}}' "$url"
curl -H "Authorization: Bearer $IOT_TOKEN" "$url"
kill "$collector"
```

POST returns 201 and adds a server timestamp in Unix milliseconds. GET returns the last 500 records across devices, oldest first. GET /health is public. Invalid readings return 400 and missing or incorrect tokens return 401.

Use 1–16 numeric metrics per reading, up to 4096 bytes. Device and metric names accept letters, digits, underscores and hyphens, 1–32 characters with no leading hyphen. The database keeps 10,000 readings. Set IOT_DB to change its path.

## Limits and tests

Run `python -m unittest` for a temporary database test. This prototype uses plain HTTP and one shared read/write token. Keep it off the public internet. Android can suspend background processes. Check /health after sleep and restart if necessary. Keep databases and credentials outside version control.

## Verification status

Prototype. Python tests passed on Linux. Android testing is pending. On the phone run the tests, send a reading and restart the server with the same database. Check the reading persists, then test a new reading over Wi-Fi and check access after screen lock.
