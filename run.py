
"""Fallback launcher: python run.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))
import uvicorn
if __name__ == "__main__":
    print("ACCIDENTIQ starting at http://127.0.0.1:8000")
    uvicorn.run("app:app", host="127.0.0.1", port=8000)
