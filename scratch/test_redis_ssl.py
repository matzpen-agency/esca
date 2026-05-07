import redis.asyncio as redis
import asyncio

async def test():
    try:
        print("Testing ConnectionPool.from_url with rediss:// and ssl=True...")
        # Note: this might still fail if it can't connect, but we want to see if it throws "unexpected keyword argument"
        pool = redis.ConnectionPool.from_url("rediss://localhost", ssl=True)
        print("✅ No unexpected keyword argument error")
        await pool.disconnect()
    except Exception as e:
        if "unexpected keyword argument 'ssl'" in str(e):
            print(f"❌ Failed with expected error: {e}")
        else:
            print(f"✅ No keyword argument error (other error is fine: {e})")

if __name__ == "__main__":
    asyncio.run(test())
