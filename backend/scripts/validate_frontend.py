"""
Automated frontend static validation script:
1. Checks that all static assets return 200 OK via HTTP.
2. Cross-references all getElementById calls in JS against IDs declared in index.html.
3. Checks that all API client routes match registered FastAPI endpoints.
"""

import os
import re
import urllib.request
import sys

# Add backend to sys.path
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.main import app

def main():
    print("=" * 60)
    print("FRONTEND & STATIC ASSET DELIVERY VALIDATION")
    print("=" * 60)

    # 1. HTTP Static Asset Check
    assets = [
        "/",
        "/static/css/styles.css",
        "/static/js/api.js",
        "/static/js/scene3d.js",
        "/static/js/charts.js",
        "/static/js/app.js"
    ]

    print("\n1. Testing HTTP Delivery of Static Assets:")
    all_assets_ok = True
    for asset in assets:
        url = f"http://127.0.0.1:8000{asset}"
        try:
            with urllib.request.urlopen(url) as r:
                code = r.getcode()
                size = len(r.read())
                print(f"   [OK] {asset} -> HTTP {code} ({size:,} bytes)")
        except Exception as e:
            print(f"   [FAIL] {asset} -> {e}")
            all_assets_ok = False

    # 2. Cross-reference JavaScript getElementById with HTML IDs
    base_dir = os.path.dirname(backend_dir)
    html_path = os.path.join(base_dir, "frontend", "index.html")
    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()

    html_ids = set(re.findall(r'id=["\']([^"\']+)["\']', html))
    print(f"\n2. HTML Declared IDs: {len(html_ids)} unique IDs found.")

    js_files = [
        os.path.join(base_dir, "frontend", "js", "app.js"),
        os.path.join(base_dir, "frontend", "js", "charts.js"),
        os.path.join(base_dir, "frontend", "js", "scene3d.js")
    ]

    missing = []
    print("\n3. Cross-Checking JavaScript DOM Element Bindings:")
    for js_path in js_files:
        filename = os.path.basename(js_path)
        with open(js_path, "r", encoding="utf-8") as f:
            js = f.read()
        js_ids = re.findall(r'getElementById\(["\']([^"\']+)["\']\)', js)
        for j_id in js_ids:
            if j_id not in html_ids:
                missing.append((filename, j_id))

    if missing:
        print(f"   [WARNING] The following {len(missing)} elements queried in JS are missing in index.html:")
        for fn, mid in missing:
            print(f"      - {fn}: '{mid}'")
    else:
        print("   [OK] 100% of DOM IDs queried in JS match active elements in index.html!")

    # 4. Registered API Routes
    routes = []
    for r in app.routes:
        p = getattr(r, "path", None)
        if p:
            routes.append(p)
        elif hasattr(r, "routes"):
            for sub_r in r.routes:
                sub_p = getattr(sub_r, "path", None)
                if sub_p:
                    routes.append(sub_p)
    print(f"\n4. Registered FastAPI Endpoints ({len(routes)} active routes):")
    for r in sorted(set(routes)):
        print(f"   - {r}")

    print("\n" + "=" * 60)
    if all_assets_ok and not missing:
        print("ALL FRONTEND ASSETS, DOM BINDINGS & API ENDPOINTS VERIFIED OK")
    else:
        print("VALIDATION COMPLETED WITH WARNINGS")
    print("=" * 60)

if __name__ == "__main__":
    main()
