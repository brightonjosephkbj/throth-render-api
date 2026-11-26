import json
import os
import shutil
import subprocess
import threading
from urllib.parse import urlparse

from flask import Blueprint, request, jsonify

throth_bp = Blueprint("throth", __name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
THROTH_BIN = os.path.join(BASE_DIR, "bin", "throth")

# Throth uses one shared Chromium/CDP browser.
# Prevent concurrent requests from interfering with each other.
throth_lock = threading.Lock()


def run_throth(args, timeout=180):
    if not os.path.isfile(THROTH_BIN):
        return None, ("Throth executable not found", 503)

    command = [THROTH_BIN] + args

    try:
        with throth_lock:
            result = subprocess.run(
                command,
                cwd=BASE_DIR,
                env={**os.environ, "HOME": "/root"},
                capture_output=True,
                text=True,
                timeout=timeout
            )

        if result.returncode != 0:
            return None, (
                result.stderr.strip()[:500] or "Throth command failed",
                502
            )

        try:
            return json.loads(result.stdout), None
        except json.JSONDecodeError:
            return None, ("Throth returned invalid JSON", 502)

    except subprocess.TimeoutExpired:
        return None, ("Throth request timed out", 504)
    except Exception:
        return None, ("Unable to execute Throth", 500)


@throth_bp.get("/health")
def throth_health():
    binary_exists = os.path.isfile(THROTH_BIN)
    chromium_exists = shutil.which("chromium-browser") is not None

    return jsonify({
        "service": "throth",
        "binary": binary_exists,
        "chromium": chromium_exists,
        "ready": binary_exists and chromium_exists
    })


@throth_bp.get("/search")
def throth_search():
    query = request.args.get("q", "").strip()

    if not query:
        return jsonify({"error": "Missing search query: q"}), 400

    if len(query) > 120:
        return jsonify({"error": "Search query is too long"}), 400

    data, error = run_throth(["movie", "--json", query])

    if error:
        message, status = error
        return jsonify({"error": message}), status

    return jsonify({
        "query": query,
        "results": data
    })


@throth_bp.get("/popular")
def throth_popular():
    data, error = run_throth(["popular", "--json"])

    if error:
        message, status = error
        return jsonify({"error": message}), status

    return jsonify({"results": data})


@throth_bp.get("/details")
def throth_details():
    movie_url = request.args.get("url", "").strip()

    if not movie_url:
        return jsonify({"error": "Missing movie URL: url"}), 400

    parsed = urlparse(movie_url)
    hostname = (parsed.hostname or "").lower()

    if (
        parsed.scheme not in ("http", "https")
        or not hostname
        or not (
            hostname == "goojara.to"
            or hostname.endswith(".goojara.to")
        )
        or parsed.username
        or parsed.password
    ):
        return jsonify({"error": "Only valid Goojara URLs are allowed"}), 400

    data, error = run_throth(
        ["details", movie_url],
        timeout=90
    )

    if error:
        message, status = error
        return jsonify({"error": message}), status

    return jsonify(data)


def run_throth_text(args, timeout=180):
    if not os.path.isfile(THROTH_BIN):
        return None, ("Throth executable not found", 503)

    try:
        with throth_lock:
            result = subprocess.run(
                [THROTH_BIN] + args,
                cwd=BASE_DIR,
                env={**os.environ, "HOME": "/root"},
                capture_output=True,
                text=True,
                timeout=timeout
            )

        if result.returncode != 0:
            return None, (
                result.stderr.strip()[:500] or "Throth extraction failed",
                502
            )

        stream_url = result.stdout.strip()

        parsed_stream = urlparse(stream_url)
        if parsed_stream.scheme not in ("http", "https") or not parsed_stream.netloc:
            return None, ("Throth returned an invalid stream URL", 502)

        return stream_url, None

    except subprocess.TimeoutExpired:
        return None, ("Throth extraction timed out", 504)
    except Exception:
        return None, ("Unable to execute Throth extraction", 500)


@throth_bp.get("/extract")
def throth_extract():
    movie_url = request.args.get("url", "").strip()

    if not movie_url:
        return jsonify({"error": "Missing movie URL: url"}), 400

    parsed = urlparse(movie_url)
    hostname = (parsed.hostname or "").lower()

    if (
        parsed.scheme not in ("http", "https")
        or not hostname
        or not (
            hostname == "goojara.to"
            or hostname.endswith(".goojara.to")
        )
        or parsed.username
        or parsed.password
    ):
        return jsonify({"error": "Only valid Goojara URLs are allowed"}), 400

    stream_url, error = run_throth_text(
        ["extract", movie_url],
        timeout=180
    )

    if error:
        message, status = error
        return jsonify({"error": message}), status

    return jsonify({
        "movie_url": movie_url,
        "stream_url": stream_url
    })
