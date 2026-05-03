import asyncio
import os
import sys
from esca_sdk import EscaClient

async def test_sdk():
    # Configuration
    api_key = os.getenv("ESCA_API_KEY")
    base_url = os.getenv("ESCA_BASE_URL", "http://localhost:7010")

    if not api_key:
        print("❌ Error: ESCA_API_KEY environment variable is not set.")
        print("Please set it: export ESCA_API_KEY='your_api_key_here'")
        sys.exit(1)

    print(f"📡 Connecting to Esca Broker at: {base_url}")
    client = EscaClient(api_key=api_key, base_url=base_url)

    try:
        # 1. Save data
        payload = b"Hello, Esca! This is a test payload from the SDK verification script."
        print("📤 Saving data...")
        save_result = await client.save_data(payload)
        esca_id = save_result["esca_id"]
        tier = save_result.get("tier", "unknown")
        print(f"✅ Data saved! Esca ID: {esca_id} (Tier: {tier})")

        # 2. Load data
        print("📥 Loading data back...")
        loaded_data = await client.load_head(esca_id)

        # 3. Verify
        if loaded_data == payload:
            print("✨ Verification SUCCESS: Loaded data matches the original payload!")
        else:
            print("❌ Verification FAILED: Loaded data does not match!")
            print(f"Expected: {payload}")
            print(f"Got:      {loaded_data}")
            sys.exit(1)

    except Exception as e:
        print(f"💥 An error occurred: {e}")
        if "401" in str(e):
            print("💡 Tip: Check if your API key is valid.")
        elif "ConnectError" in str(e) or "404" in str(e):
            print(f"💡 Tip: Ensure the Esca Broker is running at {base_url}")
        sys.exit(1)
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_sdk())
