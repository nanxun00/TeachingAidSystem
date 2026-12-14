"""Read-only smoke test for the isolated Java fixture on loopback."""
import argparse
import http.client
import json

parser = argparse.ArgumentParser()
parser.add_argument("--down", action="store_true", help="expect a dependency outage")
args = parser.parse_args()
for probe in ("liveness", "readiness"):
    connection = http.client.HTTPConnection("127.0.0.1", 18001, timeout=45)
    connection.request("GET", "/actuator/health/" + probe)
    response = connection.getresponse()
    expected = (503, "DOWN") if args.down and probe == "readiness" else (200, "UP")
    if response.status != expected[0] or json.load(response) != {"status": expected[1]}:
        raise SystemExit(f"{probe} failed or exposed extra fields (HTTP {response.status})")
    connection.close()
    print(probe, *expected)
