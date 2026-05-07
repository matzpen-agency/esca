import asyncio
import redis.asyncio as redis

async def check_redis():
    try:
        r = redis.from_url("redis://localhost:6379/0")
        res = await r.ping()
        print(f"Redis ping result: {res}")
    except Exception as e:
        print(f"Redis connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(check_redis())
