"""
Photo Download Diagnostic Script
Tests whether your Render server can download images via the unwebp.com proxy API.

HOW TO RUN:
  python test_photo_download.py

No extra packages needed — uses only Python stdlib (urllib, http).
"""

import urllib.request
import urllib.parse
import urllib.error
import ssl
import os
import sys
import time

# ── Test image URL (the same one from your curl test) ─────────────────────────
TEST_IMAGE_URL = "https://apps-s3-prod.utkarshapp.com/admin_v1/bundle_management/course/67466712529_12529.jpeg"

PROXY_BASE     = "https://unwebp.com/core/proxy.php?url="
PROXY_URL      = PROXY_BASE + urllib.parse.quote(TEST_IMAGE_URL, safe="")
OUTPUT_FILE    = "downloaded_test_photo.jpg"

# ─────────────────────────────────────────────────────────────────────────────

def separator(title=""):
    print("\n" + "─" * 55)
    if title:
        print(f"  {title}")
        print("─" * 55)

def test_ssl_context():
    """Check what SSL context Python can create."""
    separator("SSL / TLS CHECK")
    try:
        ctx = ssl.create_default_context()
        print(f"✅ Default SSL context created OK")
        print(f"   Protocol : {ctx.protocol}")
        print(f"   Verify   : {ctx.verify_mode}")
    except Exception as e:
        print(f"❌ SSL context error: {e}")

    try:
        ctx_no = ssl._create_unverified_context()
        print(f"✅ Unverified SSL context available (fallback option)")
    except Exception as e:
        print(f"⚠️  Unverified SSL context error: {e}")


def fetch(label, fetch_url, headers, use_ssl_verify=True, timeout=20):
    """
    Perform a GET request and return (status_code, content_type, data_bytes).
    Returns (None, None, None) on error.
    """
    separator(label)
    print(f"URL     : {fetch_url[:100]}{'...' if len(fetch_url) > 100 else ''}")
    print(f"Headers : {headers}")
    print()

    req = urllib.request.Request(fetch_url, headers=headers)

    if use_ssl_verify:
        ssl_ctx = ssl.create_default_context()
    else:
        ssl_ctx = ssl._create_unverified_context()
        print("⚠️  SSL verification disabled for this attempt")

    try:
        t0 = time.time()
        with urllib.request.urlopen(req, context=ssl_ctx, timeout=timeout) as resp:
            elapsed = round(time.time() - t0, 2)
            status       = resp.status
            content_type = resp.headers.get("Content-Type", "unknown")
            data         = resp.read()
            size         = len(data)

            print(f"✅ HTTP Status   : {status}")
            print(f"   Content-Type  : {content_type}")
            print(f"   Size          : {size:,} bytes")
            print(f"   Time          : {elapsed}s")

            if size < 1000:
                print(f"\n⚠️  Response is too small to be a real image.")
                print(f"   First 300 bytes: {data[:300]}")
                return status, content_type, None

            print(f"\n✅ Data looks valid (≥ 1000 bytes)")
            return status, content_type, data

    except urllib.error.HTTPError as e:
        print(f"❌ HTTP Error: {e.code} {e.reason}")
        try:
            body = e.read(500)
            print(f"   Response body (first 500B): {body}")
        except Exception:
            pass
        return None, None, None

    except urllib.error.URLError as e:
        print(f"❌ URL/Network Error: {e.reason}")
        if "CERTIFICATE_VERIFY_FAILED" in str(e.reason):
            print("   → SSL cert verification failed. Will retry without SSL verify.")
        return None, None, None

    except Exception as e:
        print(f"❌ Unexpected error: {type(e).__name__}: {e}")
        return None, None, None


def save_file(data: bytes, path: str):
    separator("SAVING FILE")
    try:
        with open(path, "wb") as f:
            f.write(data)
        size_kb = os.path.getsize(path) / 1024
        print(f"✅ Saved to: {path}  ({size_kb:.1f} KB)")
        print(f"   Open this file to confirm it's a valid image.")
    except Exception as e:
        print(f"❌ Could not save file: {e}")


def main():
    print("=" * 55)
    print("  PHOTO DOWNLOAD DIAGNOSTIC — Render Environment")
    print("=" * 55)
    print(f"Python version : {sys.version}")
    print(f"Platform       : {sys.platform}")
    print(f"Working dir    : {os.getcwd()}")

    test_ssl_context()

    # ── Attempt 1: Proxy with SSL verify ON (same as curl -L) ─────────────────
    status, ct, data = fetch(
        label     = "ATTEMPT 1 — Proxy URL (SSL verify ON)",
        fetch_url = PROXY_URL,
        headers   = {
            "User-Agent" : "Mozilla/5.0 (Linux; Android 10)",
            "Referer"    : "https://unwebp.com/online-photo-downloader",
            "Accept"     : "image/webp,image/apng,image/*,*/*;q=0.8",
        },
        use_ssl_verify = True,
    )

    if data:
        save_file(data, OUTPUT_FILE)
        print("\n🎉 SUCCESS — Proxy works fine on Render with SSL verify ON.")
        print("   The problem in your bot is in the HTTP library / headers, not the network.")
        return

    # ── Attempt 2: Proxy with SSL verify OFF ──────────────────────────────────
    status, ct, data = fetch(
        label     = "ATTEMPT 2 — Proxy URL (SSL verify OFF)",
        fetch_url = PROXY_URL,
        headers   = {
            "User-Agent" : "Mozilla/5.0 (Linux; Android 10)",
            "Referer"    : "https://unwebp.com/online-photo-downloader",
            "Accept"     : "image/webp,image/apng,image/*,*/*;q=0.8",
        },
        use_ssl_verify = False,
    )

    if data:
        save_file(data, OUTPUT_FILE)
        print("\n🎉 SUCCESS — Proxy works but ONLY with SSL verify OFF.")
        print("   Fix: add ssl=False (or unverified context) in your bot's aiohttp call.")
        return

    # ── Attempt 3: Direct image URL (bypass proxy entirely) ───────────────────
    status, ct, data = fetch(
        label     = "ATTEMPT 3 — Direct image URL (no proxy)",
        fetch_url = TEST_IMAGE_URL,
        headers   = {
            "User-Agent" : "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept"     : "image/webp,image/apng,image/*,*/*;q=0.8",
        },
        use_ssl_verify = True,
    )

    if data:
        save_file(data, OUTPUT_FILE)
        print("\n🎉 SUCCESS — Direct download works. Proxy is the problem.")
        print("   Fix: switch your bot to download images directly (skip the proxy).")
        return

    # ── Attempt 4: Direct URL, SSL verify OFF ─────────────────────────────────
    status, ct, data = fetch(
        label     = "ATTEMPT 4 — Direct image URL (SSL verify OFF)",
        fetch_url = TEST_IMAGE_URL,
        headers   = {
            "User-Agent" : "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept"     : "image/webp,image/apng,image/*,*/*;q=0.8",
        },
        use_ssl_verify = False,
    )

    if data:
        save_file(data, OUTPUT_FILE)
        print("\n🎉 SUCCESS — Direct download works with SSL verify OFF.")
        print("   Fix: use ssl=False in your bot's aiohttp connector.")
        return

    # ── All failed ────────────────────────────────────────────────────────────
    separator("RESULT")
    print("❌ ALL 4 ATTEMPTS FAILED.")
    print()
    print("This means Render's network is BLOCKING outbound HTTP requests")
    print("to these domains entirely (firewall / egress restriction).")
    print()
    print("What to do:")
    print("  1. Go to your Render service dashboard")
    print("  2. Check if you are on the FREE tier")
    print("     → Free tier has NO outbound networking restrictions normally,")
    print("       but some CDN/image hosts block cloud server IPs.")
    print("  3. Try upgrading to a paid Render plan (gets a static outbound IP)")
    print("  4. Or host the proxy yourself on the same server.")


if __name__ == "__main__":
    main()
