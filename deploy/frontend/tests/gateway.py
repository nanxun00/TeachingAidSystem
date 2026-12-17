"""Exercise the reviewed Nginx include with local upstreams on throwaway ports."""
import http.client
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from uuid import uuid4

BASE = Path(__file__).resolve().parents[1]
IMAGE = "nginx:1.30-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682"


def docker(*args):
    return check_output(["docker", *args], text=True, timeout=60).strip()


with TemporaryDirectory(prefix="vue-gateway-") as d:
    conf = Path(d) / "nginx.conf"
    # Both dummy upstreams listen inside the same disposable network namespace.
    conf.write_text("""pid /tmp/nginx.pid;
error_log /dev/stderr warn;
events {}
http {
    client_body_temp_path /tmp/body;
    proxy_temp_path /tmp/proxy;
    fastcgi_temp_path /tmp/fastcgi;
    uwsgi_temp_path /tmp/uwsgi;
    scgi_temp_path /tmp/scgi;
    server { listen 127.0.0.1:18002; location / { return 200 "Vue $request_uri"; } }
    server { listen 127.0.0.1:18001; location / { return 200 "Java $request_uri"; } }
    server { listen 5005; include /fixture/vue.locations.conf; }
}
""")
    # The non-root container must be able to traverse the bind-mounted file path.
    conf.chmod(0o644)
    name = "vue-gateway-" + uuid4().hex[:12]
    docker("run", "--detach", "--name", name, "--publish", "127.0.0.1::5005",
           "--read-only", "--tmpfs", "/tmp:mode=1777,size=16m", "--user", "101:101",
           "--cap-drop", "ALL", "--mount", f"type=bind,src={conf},dst=/etc/nginx/nginx.conf,readonly",
           "--mount", f"type=bind,src={BASE / 'cd/gateway.locations.conf'},dst=/fixture/vue.locations.conf,readonly",
           "--entrypoint", "nginx", IMAGE, "-g", "daemon off;")
    try:
        docker("exec", name, "nginx", "-t")
        port = int(docker("port", name, "5005/tcp").rsplit(":", 1)[1])

        def request(path, expected, body=None, location=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                conn.request("GET", path)
                response = conn.getresponse()
                actual = response.read().decode()
                assert response.status == expected, (path, response.status, actual)
                if body:
                    assert actual == body, (path, actual)
                if location:
                    assert response.getheader("Location") == location
            finally:
                conn.close()
            print("PASS", expected, path)

        request("/student/index", 200, "Vue /student/index")
        request("/api?q=a%2Fb", 308, location="/api/?q=a%2Fb")
        request("/api/edu/profile?q=a%2Fb", 200, "Java /edu/profile?q=a%2Fb")
        for path in ("/doc.html", "/api/doc.html", "/api/v3/api-docs", "/api/v3/api-docs/swagger-config",
                     "/swagger-ui/index.html", "/api/swagger-ui.html", "/api/webjars/swagger.js",
                     "/api/actuator/health/readiness", "/api/v3/api-docs;format=json",
                     "/api/v3/api-docs.yaml", "/api/swagger-resources/configuration/ui",
                     "/api/v3%2Fapi-docs"):
            request(path, 404)
    except Exception:
        run(["docker", "logs", name], check=False)
        raise
    finally:
        run(["docker", "rm", "-f", name], check=True, capture_output=True)
