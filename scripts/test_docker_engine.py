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
elif os.path.basename(ROOT_DIR) == "esca-compute":
    ROOT_DIR = os.path.abspath(os.path.join(ROOT_DIR, "..", ".."))

# Add project roots to sys.path
sys.path.append(os.path.join(ROOT_DIR, "apps", "esca-compute"))
# Add .venv site-packages to sys.path
sys.path.append(os.path.join(ROOT_DIR, ".venv", "lib", "python3.12", "site-packages"))

from compute_app.executor import DockerExecutor

# Mock Data Server
class MockDataHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Hello from the test fetcher!")

def run_mock_server(port):
    # Bind to 0.0.0.0 to be reachable from sibling containers on the same network
    server = HTTPServer(("0.0.0.0", port), MockDataHandler)
    server.serve_forever()

async def main():
    # 1. Start Mock Server in a background thread
    port = 9991
    print(f"--- Step 1: Starting Mock Data Server on port {port} ---")
    try:
        server_thread = threading.Thread(target=run_mock_server, args=(port,), daemon=True)
        server_thread.start()
        print(f"✅ Mock server started.")
    except Exception as e:
        print(f"❌ Failed to start mock server: {e}")
        print("Note: If you are running this in a sandboxed environment, this might fail.")
        sys.exit(1)
    
    # Detection of environment
    is_docker = os.path.exists("/.dockerenv") or os.getenv("ESCA_COMPUTE_PORT") is not None
    
    if is_docker:
        # Inside a container, we use our own hostname which sibling containers can resolve
        my_hostname = socket.gethostname()
        data_url = f"http://{my_hostname}:{port}/test-file"
        print(f"Detected Docker environment. Hostname: {my_hostname}")
    else:
        # On Mac/Windows with Docker Desktop, host.docker.internal reaches the host.
        data_url = f"http://host.docker.internal:{port}/test-file"
        print("Detected Host environment.")
    
    print(f"Data URL for container: {data_url}")

    # 2. Initialize DockerExecutor
    print("\n--- Step 2: Initializing DockerExecutor ---")
    try:
        executor = DockerExecutor()
        print(f"✅ DockerExecutor initialized (using image: {executor.image})")
    except Exception as e:
        print(f"❌ Failed to initialize DockerExecutor: {e}")
        sys.exit(1)

    # 3. Define the code to execute
    # This code calls the built-in get_data() function
    code = """
import sys
try:
    data = get_data()
    print(f"--- FETCHED CONTENT START ---")
    print(data.decode())
    print(f"--- FETCHED CONTENT END ---")
    print("Custom command execution: Success")
except Exception as e:
    print(f"Error in container: {e}", file=sys.stderr)
    sys.exit(1)
"""

    # 4. Run the code
    print("\n--- Step 3: Running code in Docker container ---")
    print("This will pull the image if not present and start a container.")
    result = await executor.run_python(code, data_url, "test-api-key")

    # 5. Verify results
    if result.success:
        print("\n✅ Execution Successful!")
        print("\n--- Container STDOUT ---")
        print(result.stdout)
        
        if result.stderr:
            print("--- Container STDERR ---")
            print(result.stderr)
        
        # Check if expected output is in stdout
        if "Hello from the test fetcher!" in result.stdout and "Custom command execution: Success" in result.stdout:
            print("\n✨ Verification PASSED: Fetcher and custom command worked correctly.")
        else:
            print("\n❌ Verification FAILED: Output did not contain expected strings.")
            sys.exit(1)
    else:
        print("\n❌ Execution Failed!")
        print(f"Error: {result.error}")
        if result.stdout:
            print("\n--- Container STDOUT ---")
            print(result.stdout)
        if result.stderr:
            print("\n--- Container STDERR ---")
            print(result.stderr)
        sys.exit(1)

if __name__ == "__main__":
    print("Esca Docker Engine Verification Tool")
    print("=====================================")
    asyncio.run(main())
