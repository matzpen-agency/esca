import sys
import os
import asyncio
import threading
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler

# Detection of project root
ROOT_DIR = os.getcwd()
if os.path.exists("/app"):
    ROOT_DIR = "/app"
elif os.path.basename(ROOT_DIR) == "esca":
    pass # Already at root
else:
    # Try to find root by looking for pyproject.toml or similar
    curr = ROOT_DIR
    while curr != "/":
        if os.path.exists(os.path.join(curr, "pnpm-workspace.yaml")):
            ROOT_DIR = curr
            break
        curr = os.path.dirname(curr)

# Add project roots to sys.path
sys.path.append(os.path.join(ROOT_DIR, "apps", "esca-compute"))
# Add .venv site-packages to sys.path
sys.path.append(os.path.join(ROOT_DIR, ".venv", "lib", "python3.12", "site-packages"))

from compute_app.executor import K8sExecutor

# Mock Data Server
class MockDataHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Hello from the K8s test fetcher!")

def run_mock_server(port):
    # Bind to 0.0.0.0 to be reachable from pods
    server = HTTPServer(("0.0.0.0", port), MockDataHandler)
    server.serve_forever()

async def main():
    # 1. Start Mock Server in a background thread
    port = 9992
    print(f"--- Step 1: Starting Mock Data Server on port {port} ---")
    try:
        server_thread = threading.Thread(target=run_mock_server, args=(port,), daemon=True)
        server_thread.start()
        print(f"✅ Mock server started.")
    except Exception as e:
        print(f"❌ Failed to start mock server: {e}")
        sys.exit(1)
    
    # In Docker Desktop for Mac, pods can reach the host via host.docker.internal
    data_url = f"http://host.docker.internal:{port}/test-file"
    print(f"Data URL for pod: {data_url}")

    # 2. Initialize K8sExecutor
    print("\n--- Step 2: Initializing K8sExecutor ---")
    try:
        executor = K8sExecutor()
        print(f"✅ K8sExecutor initialized (using image: {executor.image})")
    except Exception as e:
        print(f"❌ Failed to initialize K8sExecutor: {e}")
        print("Note: Make sure you have a valid kubeconfig and K8s is running.")
        sys.exit(1)

    # 3. Define the code to execute
    # This code calls the built-in get_data() function and verifies UID
    code = """
import sys
import os
try:
    uid = os.getuid()
    print(f"Running as UID: {uid}")
    
    if uid == 0:
        print("❌ ERROR: Running as ROOT!", file=sys.stderr)
        sys.exit(1)
    else:
        print(f"✅ SUCCESS: Running as non-root user ({uid})")

    data = get_data()
    print(f"--- FETCHED CONTENT START ---")
    print(data.decode())
    print(f"--- FETCHED CONTENT END ---")
    print("Custom command execution: Success")
except Exception as e:
    print(f"Error in pod: {e}", file=sys.stderr)
    import traceback
    traceback.print_exc()
    sys.exit(1)
"""

    # 4. Run the code
    print("\n--- Step 3: Running code in K8s Pod ---")
    print("This will create a pod, wait for completion, and fetch logs.")
    result = await executor.run_python(code, data_url, "test-api-key")

    # 5. Verify results
    if result.success:
        print("\n✅ Execution Successful!")
        print("\n--- Pod Output ---")
        print(result.stdout)
        
        # Check if expected output is in stdout
        if "Hello from the K8s test fetcher!" in result.stdout and "SUCCESS: Running as non-root user" in result.stdout:
            print("\n✨ Verification PASSED: Security and data fetching worked correctly.")
        else:
            print("\n❌ Verification FAILED: Output did not contain expected strings.")
            sys.exit(1)
    else:
        print("\n❌ Execution Failed!")
        print(f"Error: {result.error}")
        if result.stdout:
            print("\n--- Pod Output ---")
            print(result.stdout)
        sys.exit(1)

if __name__ == "__main__":
    print("Esca K8s Engine Verification Tool")
    print("==================================")
    asyncio.run(main())
