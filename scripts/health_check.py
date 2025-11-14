#!/usr/bin/env python
"""
Quick health check script to verify all services are running and accessible.
Run this before starting the application to ensure proper setup.
"""
import sys
import requests
from pymongo import MongoClient
import redis

def check_mongodb(uri="mongodb://localhost:27017/sperm_app"):
    """Check MongoDB connection"""
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=2000)
        client.server_info()
        print("✅ MongoDB is accessible")
        return True
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        return False

def check_redis(url="redis://localhost:6379/0"):
    """Check Redis connection"""
    try:
        r = redis.from_url(url, socket_connect_timeout=2)
        r.ping()
        print("✅ Redis is accessible")
        return True
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        return False

def check_backend(base_url="http://localhost:8000"):
    """Check if backend API is running"""
    try:
        response = requests.get(f"{base_url}/health", timeout=2)
        if response.status_code == 200:
            print(f"✅ Backend API is running at {base_url}")
            return True
        else:
            print(f"⚠️ Backend returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print(f"❌ Backend API is not running at {base_url}")
        return False
    except Exception as e:
        print(f"❌ Backend check failed: {e}")
        return False

def check_argon2():
    """Check if argon2-cffi is installed"""
    try:
        from argon2 import PasswordHasher
        PasswordHasher()
        print("✅ argon2-cffi is installed")
        return True
    except ImportError:
        print("❌ argon2-cffi is not installed. Run: pip install argon2-cffi")
        return False
    except Exception as e:
        print(f"❌ argon2-cffi check failed: {e}")
        return False

def main():
    print("=" * 60)
    print("Sperm Motility Analysis - Health Check")
    print("=" * 60)
    print()
    
    results = []
    
    print("Checking dependencies...")
    results.append(check_argon2())
    print()
    
    print("Checking infrastructure services...")
    results.append(check_mongodb())
    results.append(check_redis())
    print()
    
    print("Checking application services...")
    backend_ok = check_backend()
    results.append(backend_ok)
    print()
    
    print("=" * 60)
    if all(results):
        print("✅ All checks passed! Ready to start.")
        print()
        print("Next steps:")
        if not backend_ok:
            print("  1. Start backend: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload")
            print("  2. Start worker: celery -A worker.celery_app.celery_app worker --loglevel=INFO -Q analysis")
            print("  3. Start frontend: streamlit run frontend/app.py")
        else:
            print("  Backend is already running!")
            print("  1. Start worker: celery -A worker.celery_app.celery_app worker --loglevel=INFO -Q analysis")
            print("  2. Start frontend: streamlit run frontend/app.py")
    else:
        print("❌ Some checks failed. Please fix the issues above.")
        print()
        print("Common fixes:")
        print("  - MongoDB: docker run -d --name mongo -p 27017:27017 mongo:7")
        print("  - Redis: docker run -d --name redis -p 6379:6379 redis:7")
        print("  - argon2-cffi: pip install argon2-cffi")
    print("=" * 60)
    
    return 0 if all(results) else 1

if __name__ == "__main__":
    sys.exit(main())
