#!/usr/bin/env python3
"""Use the managed HTTPS identity for the DTOS publisher's existing API calls.

An expired GH_TOKEN defeats the proxy's current authorization. This client
sends the same documented GitHub requests without a stale credential header.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse

REPOSITORY = "Richarddavis47/dtos"
API_ORIGIN = "https://api.github.com"


def request(endpoint, method="GET", data=None, headers=()):
    if endpoint.startswith("/"):
        endpoint = endpoint[1:]
    if not (endpoint == "graphql" or endpoint == "user" or endpoint.startswith(f"repos/{REPOSITORY}/")):
        raise RuntimeError(f"Unexpected GitHub endpoint {endpoint}")
    args = ["curl", "-sS", "--max-time", "120", "--proto", "=https",
            "--request", method, "--write-out", "\n%{http_code}",
            "--header", "Accept: application/vnd.github+json"]
    for header in headers:
        if header.partition(":")[0].strip().casefold() == "authorization":
            raise RuntimeError("This client uses the configured proxy identity")
        args += ["--header", header]
    if data is not None:
        args += ["--header", "Content-Type: application/json", "--data-binary", "@-"]
    response = subprocess.check_output([*args, f"{API_ORIGIN}/{endpoint}"], input=data)
    body, status = response.rsplit(b"\n", 1)
    if not 200 <= int(status) < 300:
        try:
            message = json.loads(body).get("message", "Request failed")
        except (ValueError, AttributeError):
            message = "Request failed"
        raise RuntimeError(f"{message} (HTTP {int(status)})")
    return body


def variables(fields):
    values = {}
    for field in fields:
        name, delimiter, value = field.partition("=")
        if not delimiter or not name:
            raise RuntimeError("GitHub request fields must have a name and value")
        values[name] = value
    return values


def api(arguments):
    parser = ArgumentParser()
    parser.add_argument("endpoint")
    parser.add_argument("-X", "--method")
    parser.add_argument("-f", "--raw-field", action="append", default=[])
    parser.add_argument("--input")
    parser.add_argument("--jq")
    parser.add_argument("-H", "--header", action="append", default=[])
    options = parser.parse_args(arguments)
    data = None
    if options.input is not None:
        data = sys.stdin.buffer.read() if options.input == "-" else Path(options.input).read_bytes()
    if options.raw_field:
        if data is not None:
            raise RuntimeError("Choose fields or a request body")
        fields = variables(options.raw_field)
        if options.endpoint == "graphql":
            query = fields.pop("query")
            fields = {"query": query, "variables": fields}
        data = json.dumps(fields).encode()
    method = options.method or ("POST" if data is not None else "GET")
    body = request(options.endpoint, method, data, options.header)
    if options.jq is not None:
        return subprocess.run(["jq", "-r", options.jq], input=body, check=False).returncode
    if body:
        sys.stdout.buffer.write(body + b"\n")
    return 0


def create_draft(arguments):
    parser = ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("--repo", required=True, choices=[REPOSITORY])
    parser.add_argument("--draft", action="store_true", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--notes-file", type=Path, required=True)
    options = parser.parse_args(arguments)
    if options.tag != "v1.22.131":
        raise RuntimeError("Unexpected draft release version")
    data = dict(tag_name=options.tag, target_commitish=options.target,
                name=options.title, body=options.notes_file.read_text(),
                draft=options.draft, prerelease=False)
    body = request(f"repos/{REPOSITORY}/releases", "POST", json.dumps(data).encode())
    result = json.loads(body)
    if not result["draft"] or result["tag_name"] != options.tag:
        raise RuntimeError("GitHub did not return the requested draft")
    print(result["html_url"])
    return 0


def dispatch(arguments):
    parser = ArgumentParser()
    parser.add_argument("workflow", choices=["canonical-release-recovery.yml"])
    parser.add_argument("--repo", required=True, choices=[REPOSITORY])
    parser.add_argument("--ref", required=True, choices=["release/2346-actions-publisher"])
    parser.add_argument("-f", "--raw-field", action="append", default=[])
    options = parser.parse_args(arguments)
    inputs = variables(options.raw_field)
    if inputs.get("release_operation") not in {"prepare", "publish"}:
        raise RuntimeError("Unexpected guarded publisher operation")
    payload = json.dumps(dict(ref=options.ref, inputs=inputs)).encode()
    request(f"repos/{REPOSITORY}/actions/workflows/{options.workflow}/dispatches", "POST", payload)
    return 0


def download_checksum(arguments):
    parser = ArgumentParser()
    parser.add_argument("tag", choices=["v1.22.131"])
    parser.add_argument("--repo", required=True, choices=[REPOSITORY])
    parser.add_argument("--pattern", required=True, choices=["SHA256SUMS"])
    parser.add_argument("--dir", required=True, type=Path)
    options = parser.parse_args(arguments)
    release = json.loads(request(f"repos/{REPOSITORY}/releases/tags/{options.tag}"))
    if release["draft"] or not release.get("immutable") or release["tag_name"] != options.tag:
        raise RuntimeError("No matching immutable release")
    assets = [row for row in release["assets"] if row["name"] == options.pattern]
    if len(assets) != 1:
        raise RuntimeError("No unique release checksum attachment")
    url = assets[0]["browser_download_url"]
    expected = f"/{REPOSITORY}/releases/download/{options.tag}/{options.pattern}"
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.path != expected:
        raise RuntimeError("Unexpected release checksum URL")
    destination = options.dir / options.pattern
    if destination.exists():
        raise RuntimeError("Refusing to replace an existing checksum file")
    subprocess.run(["curl", "-fsSL", "--max-time", "120", "--proto", "=https", "--proto-redir", "=https",
                    "--output", str(destination), url], check=True)
    return 0


def main(arguments):
    if arguments[:1] == ["api"]:
        return api(arguments[1:])
    if arguments[:2] == ["release", "create"]:
        return create_draft(arguments[2:])
    if arguments[:2] == ["workflow", "run"]:
        return dispatch(arguments[2:])
    if arguments[:2] == ["release", "download"]:
        return download_checksum(arguments[2:])
    raise RuntimeError("Unsupported command for the DTOS release client")


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"GitHub request failed. {error}", file=sys.stderr)
        sys.exit(1)
